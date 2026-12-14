"""R-b (0.56.0): the client library, `/library CLIENT --add / --promote / --version` (spec section 6).

`workspaces/COMPRAS/library/1_sources/<kind>/` is shared by the projects of one client. It has its own registry (rows
`L-NN`, same module as the project's `F-NN`), changes only through `/library`, and a promoted file is MOVED out of the
project, so every refusal is checked to leave the whole tree as it was. Synthetic Compras domain only: client COMPRAS,
projects PROV_ALTA and PROV_PORTAL. The canary secret is assembled at run time.
"""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from tests.h29a_support import (
    CLIENT, OWN, PA, PORTAL, JsonBackend, cli, drop, ingest_request, init_project, ok, project_dir, registry, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

CANARY = "-".join(("Qx9", "Proveedores", "42"))
CATALOG = "# Catalogo de proveedores\n\nEl catalogo lista los rubros que Compras habilita para el alta.\n"
CATALOG_V2 = CATALOG + "\nRubro nuevo: servicios de mantenimiento.\n"
SAD = "# SAD del alta\n\nEl alta de proveedores valida el CUIT contra el padron.\n"
SECRET_NOTE = f"# Conexion\n\nEl batch lee el padron.\npassword={CANARY}\nLa validacion del CUIT va antes del alta.\n"
LIBRARY = Path("workspaces") / CLIENT / "library"


def _write(name: str, text: str) -> Path:
    path = Path("outside") / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path.resolve()


def _manifest(client: str = CLIENT) -> dict:
    return json.loads((Path("workspaces") / client / "library" / ".sentinel" / "state" / "library_manifest.json").read_text(encoding="utf-8"))


def _project_manifest(project: str, client: str = CLIENT) -> dict:
    return json.loads((project_dir(project, client) / ".sentinel" / "state" / "source_manifest.json").read_text(encoding="utf-8"))


def _snapshot() -> dict[str, str]:
    """Every file under `workspaces/` with its hash, but not the lock files (a refusal may create the empty library
    folder and its lock; it moves and writes nothing else)."""
    found = {}
    for path in sorted(Path("workspaces").rglob("*")):
        if path.is_file() and path.name != "lock":
            found[path.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def _project_source(project: str, name: str, text: str, kind: str = "technology", client: str = CLIENT) -> dict:
    """A source dropped in the project's `1_sources/<kind>/` and registered where it is (`/sync`); returns its F-NN row."""
    drop(project_dir(project, client), f"1_sources/{kind}/{name}", text)
    ok("sync", project)
    row = next(r for r in registry(project) if any(p.endswith(f"1_sources/{kind}/{name}") for p in r["paths"]))
    return row


def _setup(*extra_projects: str) -> Path:
    """COMPRAS with PROV_ALTA (and the extra projects), each with its request ingested so `/sync` registers dropped files."""
    base = init_project(PA, "--client", CLIENT, client=CLIENT)
    ingest_request(base, PA)
    for extra in extra_projects:
        ingest_request(init_project(extra, "--client", CLIENT, client=CLIENT), extra)
    return base


class TestAdd(unittest.TestCase):
    def test_add_registers_L_row_once_and_copies_into_kind_folder(self) -> None:
        with workdir():
            _setup()
            source = _write("catalogo.md", CATALOG)
            res = ok("library", CLIENT, "--add", str(source), "--kind", "product")
            row = res.json["library_row"]
            self.assertEqual(row["id"], "L-01")
            self.assertEqual(row["kind"], "product")
            target = LIBRARY / "1_sources" / "product" / "catalogo.md"
            self.assertEqual(target.read_text(encoding="utf-8"), CATALOG)
            self.assertTrue(source.is_file())  # a file from outside is copied, never moved
            self.assertTrue(row["paths"][0].endswith("workspaces/COMPRAS/library/1_sources/product/catalogo.md"))
            manifest = _manifest()
            self.assertEqual(manifest["id_prefix"], "L")
            self.assertEqual([r["id"] for r in manifest["registry"]], ["L-01"])
            # a file already in its kind folder is registered where it is, never copied again
            dropped = drop(Path("workspaces") / CLIENT / "library", "1_sources/quality/criterios.md", "# Criterios\n\nAceptacion del alta.\n")
            res = ok("library", CLIENT, "--add", str(dropped), "--kind", "quality")
            self.assertEqual(res.json["library_row"]["id"], "L-02")
            self.assertEqual(sorted(p.name for p in (LIBRARY / "1_sources" / "quality").iterdir()), ["criterios.md"])
            # a file in one kind folder is not added as another kind
            refused = cli("library", CLIENT, "--add", str(dropped), "--kind", "product")
            self.assertEqual(refused.code, 3, refused.err)
            self.assertEqual(cli("library", CLIENT, "--add", str(source)).code, 3, "--kind is required")  # a file from outside needs its kind

    def test_add_same_content_twice_reuses_row(self) -> None:
        with workdir():
            _setup()
            first = _write("catalogo.md", CATALOG)
            second = _write("copia.md", CATALOG)
            one = ok("library", CLIENT, "--add", str(first), "--kind", "product").json
            two = ok("library", CLIENT, "--add", str(second), "--kind", "product").json
            self.assertEqual(one["library_row"]["id"], two["library_row"]["id"])
            self.assertTrue(two["reused"])
            self.assertEqual(sorted(p.name for p in (LIBRARY / "1_sources" / "product").iterdir()), ["catalogo.md"])
            self.assertEqual(len(_manifest()["registry"]), 1)

    def test_add_redacts_secret_and_keeps_original_in_library_cache(self) -> None:
        with workdir():
            _setup()
            source = _write("conexion.md", SECRET_NOTE)
            res = ok("library", CLIENT, "--add", str(source), "--kind", "technology")
            row = res.json["library_row"]
            copy = LIBRARY / "1_sources" / "technology" / "conexion.md"
            text = copy.read_text(encoding="utf-8")
            self.assertNotIn(CANARY, text)
            self.assertIn("<SECRETO:credential>", text)
            self.assertIn("La validacion del CUIT", text)
            original = LIBRARY / ".sentinel" / "cache" / "originals" / row["id"] / "conexion.md"
            self.assertEqual(original.read_text(encoding="utf-8"), SECRET_NOTE)
            # nothing outside the git-ignored cache holds the secret (the library folder is versioned with the client)
            for path in LIBRARY.rglob("*"):
                if path.is_file() and ".sentinel/cache" not in path.as_posix():
                    self.assertNotIn(CANARY, path.read_text(encoding="utf-8", errors="ignore"), path.as_posix())
            self.assertIn("library/.sentinel/cache/", (Path("workspaces") / CLIENT / ".gitignore").read_text(encoding="utf-8"))
            self.assertNotIn(CANARY, res.out + res.err)
            self.assertEqual(row["hash"], hashlib.sha256(text.encode("utf-8")).hexdigest())  # the row is the redacted content

    def test_unknown_client_and_own_client(self) -> None:
        with workdir():
            source = _write("catalogo.md", CATALOG)
            self.assertEqual(cli("library", "NOPE", "--add", str(source), "--kind", "product").code, 3)
            ok("init", PA)  # `_own`
            res = ok("library", OWN, "--add", str(source), "--kind", "product")
            self.assertEqual(res.json["library_row"]["id"], "L-01")
            self.assertTrue((Path("workspaces") / OWN / "library" / "1_sources" / "product" / "catalogo.md").is_file())
            two = cli("library", CLIENT, "--add", str(source), "--kind", "product", "--promote", PA, "F-01")
            self.assertEqual(two.code, 3)  # exactly one action per call
            self.assertEqual(cli("library", OWN).code, 3)  # and at least one


class TestPromote(unittest.TestCase):
    def test_promote_moves_file_and_leaves_link(self) -> None:
        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            old_key = next(p for p in row["paths"] if p.endswith("1_sources/technology/sad.md"))
            project_file = project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad.md"
            self.assertTrue(project_file.is_file())
            res = ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertFalse(project_file.exists())  # moved, not copied
            library_file = LIBRARY / "1_sources" / "technology" / "sad.md"
            self.assertEqual(library_file.read_text(encoding="utf-8"), SAD)
            self.assertEqual([p.name for p in (LIBRARY / "1_sources").rglob("sad.md")], ["sad.md"])  # once
            lrow = res.json["library_row"]
            self.assertEqual(lrow["id"], "L-01")
            project_row = next(r for r in registry(PA) if r["id"] == row["id"])
            library_key = lrow["paths"][0]
            self.assertEqual(project_row["link"], {"client_id": CLIENT, "library_id": "L-01", "path": library_key,
                                                   "sha256": lrow["hash"]})
            self.assertEqual(project_row["paths"][0], library_key)  # the library key first
            self.assertIn(old_key, project_row["paths"])  # the old project key stays as an alias
            self.assertEqual(project_row["hash"], lrow["hash"])
            self.assertEqual(project_row["validity"], "current")
            self.assertIn(row["id"], [r["id"] for r in ok("sources", PA).json["registry"]])  # the registry still lists it
            self.assertIn("L-01", (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8"))
            self.assertIn(row["id"], (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8"))
            self.assertEqual(cli("status", PA).code, 0)

    def test_promote_refusals(self) -> None:
        cases = {"other client": "belongs to client", "hand-edited": "hand edit", "change only": "belongs to a change",
                 "retired row": "not current", "destination clash": "different content", "already linked": "already linked"}
        for case, reason in cases.items():
            with self.subTest(case), workdir():
                _setup()
                project, source_id, extra = PA, None, []
                if case == "other client":
                    ok("init", PORTAL)  # under _own
                    ingest_request(project_dir(PORTAL, OWN), PORTAL)
                    project = PORTAL
                    row = _project_source(PORTAL, "sad.md", SAD, client=OWN)
                elif case == "change only":
                    change = _write("cambio.md", "# Cambio\n\nAgregar el rubro nuevo al alta.\n")
                    ok("ingest", PA, "--source", str(change), "--change")
                    row = next(r for r in registry(PA) if any("4_changes/" in p.replace("\\", "/") and p.endswith("cambio.md") for p in r["paths"]))
                else:
                    row = _project_source(PA, "sad.md", SAD)
                source_id = row["id"]
                if case == "hand-edited":
                    target = project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad.md"
                    target.write_text(SAD + "\nLinea editada a mano.\n", encoding="utf-8")
                elif case == "retired row":
                    ok("sources", PA, "--id", source_id, "--retire", "--reason", "documento muerto")
                elif case == "destination clash":
                    ok("library", CLIENT, "--add", str(_write("sad.md", "# Otro SAD\n\nContenido distinto.\n")), "--kind", "technology")
                elif case == "already linked":
                    ok("library", CLIENT, "--promote", PA, source_id)
                before = _snapshot()
                res = cli("library", CLIENT, "--promote", project, source_id)
                self.assertEqual(res.code, 3, res.err)
                self.assertIn(reason, res.err)
                self.assertEqual(_snapshot(), before, "a refusal moves and writes nothing")

    def test_promote_unknown_row_and_bad_ids(self) -> None:
        with workdir():
            _setup()
            before = _snapshot()
            self.assertEqual(cli("library", CLIENT, "--promote", PA, "F-77").code, 3)
            self.assertEqual(cli("library", CLIENT, "--promote", PA, "L-01").code, 3)
            self.assertEqual(cli("library", CLIENT, "--promote", "../PROV", "F-01").code, 3)
            self.assertEqual(_snapshot(), before)

    def test_promote_never_moves_originals(self) -> None:
        with workdir():
            _setup()
            drop(project_dir(PA, CLIENT), "1_sources/technology/conexion.md", SECRET_NOTE)
            ok("sync", PA)
            row = next(r for r in registry(PA) if any(p.endswith("conexion.md") for p in r["paths"]))
            original = project_dir(PA, CLIENT) / ".sentinel" / "cache" / "originals" / row["id"] / "conexion.md"
            self.assertEqual(original.read_text(encoding="utf-8"), SECRET_NOTE)
            res = ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(original.read_text(encoding="utf-8"), SECRET_NOTE)  # the original stays in the project cache
            self.assertFalse((LIBRARY / ".sentinel" / "cache" / "originals").exists())  # and no original reached the library
            for path in LIBRARY.rglob("*"):
                if path.is_file():
                    self.assertNotIn(CANARY, path.read_text(encoding="utf-8", errors="ignore"), path.as_posix())
            self.assertNotIn(CANARY, res.out + res.err)
            self.assertNotIn(CANARY, (LIBRARY / "1_sources" / "technology" / "conexion.md").read_text(encoding="utf-8"))

    def test_promote_refuses_a_library_folder_that_is_a_link_out_and_a_row_path_outside_the_project(self) -> None:
        import shutil
        import tempfile

        from tests.test_path_aliases import make_alias

        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            outside = Path(tempfile.mkdtemp(prefix="sentinel_outside_"))
            self.addCleanup(shutil.rmtree, outside, True)
            # the library kind folder is a junction/symlink to a folder outside the client
            (LIBRARY / "1_sources").mkdir(parents=True)
            if not make_alias(outside, LIBRARY / "1_sources" / "technology"):
                self.skipTest("cannot create a junction/symlink here")
            before = _snapshot()
            res = cli("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.code, 3, res.err)
            self.assertEqual(list(outside.iterdir()), [])
            self.assertTrue((project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad.md").is_file())
            self.assertEqual({k: v for k, v in _snapshot().items() if "/library/1_sources/technology" not in k}, {k: v for k, v in before.items() if "/library/1_sources/technology" not in k})
            self.assertEqual(cli("library", CLIENT, "--add", str(_write("x.md", CATALOG)), "--kind", "technology").code, 3)
            self.assertEqual(list(outside.iterdir()), [])
        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            # a hand-edited manifest points the row at a file outside the project: it is never moved
            stray = Path(tempfile.mkdtemp(prefix="sentinel_stray_")) / "ajeno.md"
            self.addCleanup(shutil.rmtree, stray.parent, True)
            stray.write_text(SAD, encoding="utf-8", newline="\n")
            manifest_path = project_dir(PA, CLIENT) / ".sentinel" / "state" / "source_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in manifest["registry"]:
                if item["id"] == row["id"]:
                    item["paths"] = [stray.as_posix()]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            before = _snapshot()
            self.assertEqual(cli("library", CLIENT, "--promote", PA, row["id"]).code, 3)
            self.assertTrue(stray.is_file())
            self.assertEqual(_snapshot(), before)

    def test_promote_same_content_in_library_links_without_a_second_file(self) -> None:
        with workdir():
            _setup()
            ok("library", CLIENT, "--add", str(_write("sad-compartido.md", SAD)), "--kind", "technology")
            row = _project_source(PA, "sad.md", SAD)
            res = ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.json["library_row"]["id"], "L-01")  # the row that has this content
            self.assertEqual([p.name for p in (LIBRARY / "1_sources").rglob("*.md")], ["sad-compartido.md"])
            self.assertFalse((project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad.md").exists())
            self.assertEqual(next(r for r in registry(PA) if r["id"] == row["id"])["link"]["library_id"], "L-01")


class TestVersions(unittest.TestCase):
    def test_propagate_version_opens_candidate_for_each_linked_row(self) -> None:
        with workdir():
            _setup(PORTAL)
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--promote", PA, row["id"])
            # PROV_PORTAL follows the same document through a hand-built linked row
            alta_row = next(r for r in _project_manifest(PA)["registry"] if r["id"] == row["id"])
            path = project_dir(PORTAL, CLIENT) / ".sentinel" / "state" / "source_manifest.json"
            portal_row = {**alta_row, "id": "F-01", "events": [], "paths": [alta_row["link"]["path"]]}
            path.write_text(json.dumps({"sources": {}, "registry": [portal_row], "next_source_number": 2}), encoding="utf-8")
            new_file = _write("sad.md", SAD + "\nVersion 2: el alta tambien valida el rubro.\n")
            res = ok("library", CLIENT, "--version", "L-01", str(new_file))
            self.assertEqual(res.json["library_row"]["id"], "L-02")
            self.assertEqual(res.json["candidates"], {PA: "F-03", PORTAL: "F-02"})
            self.assertEqual(res.json["superseded"], "L-01")
            self.assertEqual(sorted(res.json["confirm_with"]),
                             sorted([f"/sources {PA} --id {row['id']} --superseded-by F-03", f"/sources {PORTAL} --id F-01 --superseded-by F-02"]))
            library = _manifest()
            old, new = library["registry"]
            self.assertEqual((old["validity"], old["superseded_by"]), ("superseded", "L-02"))
            self.assertEqual(new["validity"], "current")
            self.assertEqual(sorted(p.name for p in (LIBRARY / "1_sources" / "technology").iterdir()), ["sad-2.md", "sad.md"])  # the old file stays
            for project, old_id, new_id in ((PA, row["id"], "F-03"), (PORTAL, "F-01", "F-02")):
                rows = {r["id"]: r for r in _project_manifest(project)["registry"]}
                candidate = rows[new_id]
                self.assertEqual(candidate["pending_version_of"], old_id)
                self.assertEqual(candidate["link"]["library_id"], "L-02")
                self.assertEqual(candidate["link"]["sha256"], new["hash"])
                self.assertEqual(candidate["validity"], "current")
                self.assertEqual(rows[old_id]["validity"], "current", "no project row is superseded")
                self.assertEqual(rows[old_id]["link"]["library_id"], "L-01")
            # the BA of one project confirms its candidate; the other project still waits
            ok("sources", PA, "--id", row["id"], "--superseded-by", "F-03")
            self.assertEqual({r["id"]: r["validity"] for r in registry(PA)}, {"F-01": "current", row["id"]: "superseded", "F-03": "current"})
            self.assertEqual({r["id"]: r["validity"] for r in registry(PORTAL)}, {"F-01": "current", "F-02": "current"})
            # the same version again is not a new version
            self.assertEqual(cli("library", CLIENT, "--version", "L-02", str(new_file)).code, 3)
            self.assertEqual(cli("library", CLIENT, "--version", "L-01", str(_write("otro.md", "# otro\n"))).code, 3)  # L-01 is superseded

    def test_linked_projects_and_propagate_are_the_interfaces_of_the_link(self) -> None:
        from sentinel import library

        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(library.linked_projects(CLIENT, "L-01"), [(PA, row["id"])])
            self.assertEqual(library.linked_projects(CLIENT, "L-09"), [])
            self.assertEqual(library.load_library(CLIENT)["registry"][0]["id"], "L-01")


class TestFixRound1(unittest.TestCase):
    def test_add_refuses_a_cached_original(self) -> None:
        with workdir():
            _setup()
            drop(project_dir(PA, CLIENT), "1_sources/technology/conexion.md", SECRET_NOTE)
            ok("sync", PA)
            cached = next((project_dir(PA, CLIENT) / ".sentinel" / "cache" / "originals").rglob("conexion.md"))
            before = _snapshot()
            res = cli("library", CLIENT, "--add", str(cached), "--kind", "technology")
            self.assertEqual(res.code, 3, res.err)
            self.assertIn(".sentinel/cache", res.err)
            self.assertEqual(_snapshot(), before)
            self.assertFalse((LIBRARY / ".sentinel" / "state" / "library_manifest.json").exists())
            self.assertEqual(cli("library", CLIENT, "--version", "L-01", str(cached)).code, 3)

    def test_superseded_twin_is_refused_naming_the_current_version(self) -> None:
        with workdir():
            _setup()
            ok("library", CLIENT, "--add", str(_write("sad.md", SAD)), "--kind", "technology")
            ok("library", CLIENT, "--version", "L-01", str(_write("sad.md", SAD + "\nVersion 2.\n")))
            row = _project_source(PA, "sad-viejo.md", SAD)
            before = _snapshot()
            res = cli("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.code, 3, res.err)
            self.assertIn("L-02", res.err)
            self.assertEqual(_snapshot(), before)
            res = cli("library", CLIENT, "--add", str(_write("otra.md", SAD)), "--kind", "technology")
            self.assertEqual(res.code, 3, res.err)
            self.assertIn("L-02", res.err)

    def test_twin_promote_keeps_the_project_media_and_rollback_keeps_an_orphan(self) -> None:
        with workdir():
            _setup()
            ok("library", CLIENT, "--add", str(_write("sad-compartido.md", SAD)), "--kind", "technology")
            row = _project_source(PA, "sad.md", SAD)
            media = project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad_media"
            media.mkdir()
            (media / "img.png").write_bytes(b"png")
            ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertTrue((media / "img.png").is_file())
            # an unregistered file with identical bytes already at the destination survives a failed promote
            row2 = _project_source(PA, "otro.md", SAD + "\nOtro.\n")
            orphan = drop(Path("workspaces") / CLIENT / "library", "1_sources/technology/otro.md", SAD + "\nOtro.\n")
            from unittest.mock import patch

            from sentinel import library

            with patch.object(library, "save_library", side_effect=RuntimeError("boom")):
                self.assertEqual(cli("library", CLIENT, "--promote", PA, row2["id"]).code, 1)
            self.assertTrue(orphan.is_file())
            self.assertTrue((project_dir(PA, CLIENT) / "1_sources" / "technology" / "otro.md").is_file())


class TestStackedVersions(unittest.TestCase):
    """0.58.0 A1: a newer library version supersedes the older still-pending candidate; only the latest stays pending."""

    def _three_versions(self):
        row = _project_source(PA, "sad.md", SAD)
        ok("library", CLIENT, "--promote", PA, row["id"])
        ok("library", CLIENT, "--version", "L-01", str(_write("sad.md", SAD + "\nVersion 2.\n")))
        res = ok("library", CLIENT, "--version", "L-02", str(_write("sad.md", SAD + "\nVersion 3.\n")))
        return row, res

    def test_three_stacked_versions_leave_one_pending_pointing_at_the_current_row(self) -> None:
        with workdir():
            _setup()
            row, res = self._three_versions()
            self.assertEqual(res.json["candidates"], {PA: "F-04"})
            rows = {r["id"]: r for r in _project_manifest(PA)["registry"]}
            self.assertEqual(rows[row["id"]]["validity"], "current")
            self.assertEqual(rows["F-04"]["pending_version_of"], row["id"])  # the confirmed row, not the superseded candidate
            self.assertEqual(rows["F-04"]["link"]["library_id"], "L-03")
            self.assertEqual(rows["F-04"]["validity"], "current")
            old_candidate = rows["F-03"]
            self.assertEqual((old_candidate["validity"], old_candidate["superseded_by"]), ("superseded", "F-04"))
            self.assertIsNone(old_candidate["pending_version_of"])
            self.assertIn("L-03", old_candidate["reason"])
            self.assertIn("validity:superseded", [e["via"] for e in old_candidate["events"]])
            pending = [r["id"] for r in rows.values() if r.get("pending_version_of") and r["validity"] == "current"]
            self.assertEqual(pending, ["F-04"])
            self.assertEqual(res.json["confirm_with"], [f"/sources {PA} --id {row['id']} --superseded-by F-04"])

    def test_client_md_shows_one_pending_version_and_the_latest_still_confirms(self) -> None:
        with workdir():
            _setup()
            row, _ = self._three_versions()
            text = (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8")
            pending = text.split("## Pending library versions", 1)[1]
            self.assertEqual(pending.count("(candidate"), 1)
            self.assertIn(f"{PA}: {row['id']} → F-04 (candidate, L-03)", pending)
            ok("sources", PA, "--id", row["id"], "--superseded-by", "F-04")
            self.assertEqual({r["id"]: r["validity"] for r in registry(PA)},
                             {"F-01": "current", row["id"]: "superseded", "F-03": "superseded", "F-04": "current"})
            self.assertIn("None.", (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8").split("## Pending library versions", 1)[1])


class TestParkedMinors(unittest.TestCase):
    def test_twin_dedupe_removes_the_media_folder_it_wrote(self) -> None:
        from unittest.mock import patch

        from sentinel import source_formats

        with workdir():
            _setup()
            ok("library", CLIENT, "--add", str(_write("catalogo.md", CATALOG)), "--kind", "product")
            real = source_formats.read_source

            def with_image(source, **kw):
                got = real(source, **kw)
                got.images = [("a.png", b"png")]
                return got

            with patch.object(source_formats, "read_source", with_image):
                ok("library", CLIENT, "--add", str(_write("copia.md", CATALOG)), "--kind", "product")
            self.assertEqual(sorted(p.name for p in (LIBRARY / "1_sources" / "product").iterdir()), ["catalogo.md"])

    def test_promote_rollback_removes_media_folder_and_refreshes_client_md(self) -> None:
        from unittest.mock import patch

        from sentinel import sources

        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            media = project_dir(PA, CLIENT) / "1_sources" / "technology" / "sad_media"
            media.mkdir()
            (media / "img.png").write_bytes(b"png")
            real = sources.save_source_manifest
            calls = []

            def flaky(project_id, manifest):
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError("boom")
                return real(project_id, manifest)

            with patch.object(sources, "save_source_manifest", flaky):
                self.assertEqual(cli("library", CLIENT, "--promote", PA, row["id"]).code, 1)
            self.assertFalse((LIBRARY / "1_sources" / "technology" / "sad_media").exists())
            self.assertTrue((media / "img.png").is_file())
            self.assertNotIn("L-01", (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8"))

    def test_repoint_failure_after_commit_is_a_clear_message(self) -> None:
        from unittest.mock import patch

        from sentinel import sources

        with workdir():
            _setup()
            row = _project_source(PA, "sad.md", SAD)
            with patch.object(sources, "_repoint_moved_file", side_effect=OSError("disk full")):  # injects: a failure after the move is committed (no command can force it)
                res = cli("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.code, 3)
            self.assertNotIn("Traceback", res.err)
            self.assertIn("disk full", res.err)
            self.assertIn("L-01", res.err)
            self.assertEqual(next(r for r in registry(PA) if r["id"] == row["id"])["link"]["library_id"], "L-01")  # the move stands
            self.assertIn("L-01", (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8"))


class TestClientIndex(unittest.TestCase):
    def test_client_md_lists_library_and_pending_versions(self) -> None:
        with workdir():
            _setup()
            index = Path("workspaces") / CLIENT / "CLIENT.md"
            self.assertIn("None yet", index.read_text(encoding="utf-8"))
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--add", str(_write("catalogo.md", CATALOG)), "--kind", "product")
            text = index.read_text(encoding="utf-8")
            self.assertIn("L-01", text)
            self.assertIn("product", text)
            self.assertIn("library/1_sources/product/catalogo.md", text)
            self.assertIn("no project", text)  # nobody links it yet
            ok("library", CLIENT, "--promote", PA, row["id"])
            text = index.read_text(encoding="utf-8")
            self.assertIn(f"{PA} ({row['id']})", text)  # linked by which projects
            ok("library", CLIENT, "--version", "L-02", str(_write("sad.md", SAD + "\nVersion 2.\n")))
            text = index.read_text(encoding="utf-8")
            self.assertIn("superseded by L-03", text)
            pending = text.split("## Pending library versions", 1)[1]
            self.assertIn(f"{PA}: {row['id']} → F-03 (candidate, L-03)", pending)
            self.assertIn(f"/sources {PA} --id {row['id']} --superseded-by F-03", pending)
            # confirming the candidate (a mutating project command) refreshes CLIENT.md: nothing pending any more
            ok("sources", PA, "--id", row["id"], "--superseded-by", "F-03")
            self.assertIn("None.", index.read_text(encoding="utf-8").split("## Pending library versions", 1)[1])
            self.assertIn("Generated by Sentinel", text)


class TestPrefixes(unittest.TestCase):
    def test_library_ids_use_L_prefix_and_projects_keep_F(self) -> None:
        from sentinel.source_registry import LIBRARY_ID_RE, SOURCE_ID_RE, ensure_registry, format_source_id, open_row

        self.assertEqual(format_source_id(3), "F-03")
        self.assertEqual(format_source_id(3, "L"), "L-03")
        self.assertTrue(LIBRARY_ID_RE.match("L-12") and not LIBRARY_ID_RE.match("F-12") and not SOURCE_ID_RE.match("L-12"))
        library = ensure_registry({"id_prefix": "L", "sources": {}, "registry": [{"id": "L-07"}]})
        self.assertEqual(library["next_source_number"], 8)  # the counter reads L ids, not F ids
        row = open_row(library, "workspaces/COMPRAS/library/1_sources/product/x.md", "a" * 64, "test")
        self.assertEqual(row["id"], "L-08")
        project = {"sources": {}, "registry": [{"id": "F-04"}]}
        self.assertEqual(open_row(ensure_registry(project), "x.md", "b" * 64, "test")["id"], "F-05")
        with workdir():
            _setup()
            _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--add", str(_write("catalogo.md", CATALOG)), "--kind", "product")
            self.assertTrue(all(r["id"].startswith("F-") for r in registry(PA)))
            self.assertEqual([r["id"] for r in _manifest()["registry"]], ["L-01"])


def _close_change_in_state(project: str, change_id: str = "CHG-001", sources: tuple[str, ...] = ()) -> None:
    """A closed change of `project` listing `sources`. Injected: walking a change to its close costs a minute; the rows the
    close freezes are decided by state.json (status, sources) and the row's paths alone (0.58.0, owner ruling 4)."""
    from sentinel.workspace import read_state, update_state

    changes = dict(read_state(project, {}).get("changes") or {})
    changes[change_id] = {"status": "closed", "closed_at": "2026-12-01T10:00:00+00:00", "closed_by": "Ana", "sources": list(sources)}
    update_state(project, changes=changes)  # injects: a closed change without the minute-long walk to its close


class TestClosedChangeRows(unittest.TestCase):
    """0.58.0 (owner ruling 4, Q1 = A + C): a closed change's sources are read-only; `/library --version` skips them."""

    def _portal_follows(self, alta_row: dict) -> None:
        path = project_dir(PORTAL, CLIENT) / ".sentinel" / "state" / "source_manifest.json"
        portal_row = {**alta_row, "id": "F-01", "events": [], "paths": [alta_row["link"]["path"]]}
        path.write_text(json.dumps({"sources": {}, "registry": [portal_row], "next_source_number": 2}), encoding="utf-8")

    def test_version_skips_a_frozen_linked_row_with_a_note_and_offers_the_open_one(self) -> None:
        with workdir():
            _setup(PORTAL)
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--promote", PA, row["id"])
            alta_row = next(r for r in _project_manifest(PA)["registry"] if r["id"] == row["id"])
            self._portal_follows(alta_row)  # PROV_PORTAL linked L-01 only for its change CHG-001, now closed
            _close_change_in_state(PORTAL, sources=("F-01",))
            portal_before = _project_manifest(PORTAL)
            # a role on the frozen linked row is refused too (re-linking would modify it)
            refused = cli("sources", PORTAL, "--link", "L-01", "--role", "linea_de_base")
            self.assertEqual(refused.code, 4, refused.err)
            self.assertIn("CHG-001", refused.err)
            self.assertEqual(_project_manifest(PORTAL), portal_before)
            # review I1: reloading the frozen row's content from an outside file would set its role and authority
            reload = cli("sources", PORTAL, "--load", str(_write("sad-de-nuevo.md", SAD)), "--role", "linea_de_base")
            self.assertEqual(reload.code, 4, reload.err)
            self.assertIn("F-01 is a source of CHG-001", reload.err)
            self.assertEqual(_project_manifest(PORTAL), portal_before)
            # review I2: listing the frozen linked row in an open change would unfreeze it
            from sentinel.workspace import read_state, update_state

            changes = dict(read_state(PORTAL, {}).get("changes") or {})
            changes["CHG-002"] = {"status": "open", "sources": []}
            update_state(PORTAL, changes=changes)  # injects: an open change beside the closed one, without its ingest
            relink = cli("sources", PORTAL, "--link", "L-01", "--change", "CHG-002")
            self.assertEqual(relink.code, 4, relink.err)
            self.assertIn("F-01 is a source of CHG-001", relink.err)
            self.assertEqual(read_state(PORTAL, {})["changes"]["CHG-002"]["sources"], [])
            self.assertEqual(_project_manifest(PORTAL), portal_before)
            new_file = _write("sad.md", SAD + "\nVersion 2: el alta tambien valida el rubro.\n")
            res = cli("library", CLIENT, "--version", "L-01", str(new_file))
            self.assertEqual(res.code, 0, res.err)
            self.assertEqual(res.json["candidates"], {PA: "F-03"})  # the open project row gets its candidate
            self.assertEqual([(s["project_id"], s["source_id"], s["change_id"]) for s in res.json["skipped"]], [(PORTAL, "F-01", "CHG-001")])
            self.assertIn("CHG-001 is closed: F-01 of PROV_PORTAL is not offered the new version L-02", res.json["notes"][0])
            self.assertIn("CHG-001 is closed", res.err)
            self.assertEqual(_project_manifest(PORTAL), portal_before, "the frozen row and its manifest are untouched")
            self.assertEqual(next(r for r in _project_manifest(PA)["registry"] if r["id"] == "F-03")["pending_version_of"], row["id"])

    def test_a_pending_version_of_a_row_frozen_later_gets_no_newer_candidate(self) -> None:
        """Final review M2: the frozen check covers the confirmed row a pending version points at, not only the pending one."""
        with workdir():
            _setup(PORTAL)
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--promote", PA, row["id"])
            self._portal_follows(next(r for r in _project_manifest(PA)["registry"] if r["id"] == row["id"]))
            first = ok("library", CLIENT, "--version", "L-01", str(_write("sad.md", SAD + "\nVersion 2.\n")))
            pending = first.json["candidates"][PORTAL]
            _close_change_in_state(PORTAL, sources=("F-01",))  # F-01 sealed after its candidate was offered
            portal_before = _project_manifest(PORTAL)
            second = ok("library", CLIENT, "--version", "L-02", str(_write("sad.md", SAD + "\nVersion 3.\n")))
            self.assertNotIn(PORTAL, second.json["candidates"])
            self.assertEqual([(s["project_id"], s["source_id"], s["change_id"]) for s in second.json["skipped"]],
                             [(PORTAL, pending, "CHG-001")])
            self.assertEqual(_project_manifest(PORTAL), portal_before)

    def test_sync_says_a_new_file_with_a_frozen_rows_content_does_not_join_it(self) -> None:
        """Final review M1: no alias on a sealed row, and no silent 'joined' report either."""
        with workdir():
            _setup(PORTAL)
            row = _project_source(PA, "sad.md", SAD)
            ok("library", CLIENT, "--promote", PA, row["id"])
            self._portal_follows(next(r for r in _project_manifest(PA)["registry"] if r["id"] == row["id"]))
            _close_change_in_state(PORTAL, sources=("F-01",))
            drop(project_dir(PORTAL, CLIENT), "1_sources/technology/sad-copia.md", SAD)
            frozen_before = next(r for r in _project_manifest(PORTAL)["registry"] if r["id"] == "F-01")
            synced = ok("sync", PORTAL)  # (the request row the fixture overwrote is re-registered; not under test)
            self.assertEqual(synced.json["duplicate_content"], [])
            self.assertTrue(any("sad-copia.md has the same content as F-01, which a closed change froze" in n
                                for n in synced.json["notes"]), synced.json.get("notes"))
            after = _project_manifest(PORTAL)
            self.assertEqual(next(r for r in after["registry"] if r["id"] == "F-01"), frozen_before)
            self.assertFalse(any("sad-copia.md" in k for k in after["sources"]), "no duplicate record on a sealed row")

    def test_promote_and_every_id_flag_refuse_a_closed_change_row_and_a_shared_project_row_stays_mutable(self) -> None:
        with workdir():
            base = _setup()
            drop(base, "4_changes/CHG-001/1_sources/technology/sad-cambio.md", SAD)
            ok("sync", PA)
            frozen = next(r for r in registry(PA) if any(p.endswith("4_changes/CHG-001/1_sources/technology/sad-cambio.md") for p in r["paths"]))
            shared = _project_source(PA, "catalogo.md", CATALOG)
            _close_change_in_state(PA, sources=(frozen["id"], shared["id"]))
            before = _snapshot()
            res = cli("library", CLIENT, "--promote", PA, frozen["id"])
            self.assertEqual(res.code, 4, res.err)
            self.assertIn(f"{frozen['id']} is a source of CHG-001, which is closed (2026-12-01): read-only", res.err)
            self.assertIn(f"/status {PA} --change CHG-001", res.err)
            for flags in (["--superseded-by", shared["id"]], ["--retire", "--reason", "x"], ["--role", "linea_de_base"],
                          ["--authority", "tech_lead"], ["--kind", "product"], ["--close"], ["--current"],
                          ["--expire", "2027-01-01"], ["--cell", "brief/scope", "--mark", "reviewed", "--reason", "x"]):
                with self.subTest(flags=flags[0]):
                    res = cli("sources", PA, "--id", frozen["id"], *flags)
                    self.assertEqual(res.code, 4, res.err)
                    self.assertIn("CHG-001", res.err)
                    self.assertEqual(_snapshot(), before)
            # /sync neither reopens the frozen row nor registers a new file in the closed change's folder
            drop(base, "4_changes/CHG-001/1_sources/technology/otro.md", "# Otro\n\nNota nueva del cambio cerrado.\n")
            (base / "4_changes/CHG-001/1_sources/technology/sad-cambio.md").write_text(SAD + "\nEditado a mano.\n", encoding="utf-8")
            manifest_before = _project_manifest(PA)
            synced = ok("sync", PA)
            self.assertEqual(_project_manifest(PA)["registry"], manifest_before["registry"])
            notes = synced.json["notes"]  # review M5: said, never skipped in silence
            self.assertEqual(len(notes), 2, notes)
            self.assertTrue(any("otro.md is in the folder of CHG-001, which is closed" in n for n in notes), notes)
            self.assertTrue(any("sad-cambio.md" in n for n in notes), notes)
            self.assertIn("sentinel note:", synced.err)
            explicit = cli("sync", PA, "--source", str(base / "4_changes/CHG-001/1_sources/technology/otro.md"))
            self.assertEqual(explicit.code, 4, explicit.err)
            self.assertEqual(_project_manifest(PA)["registry"], manifest_before["registry"])
            # review I3: a mutable row cannot write a frozen one through --superseded-by or --replacement
            manifest_before = _project_manifest(PA)
            for flags in (["--superseded-by", frozen["id"]], ["--retire", "--reason", "x", "--replacement", frozen["id"]]):
                with self.subTest(other=flags[0]):
                    res = cli("sources", PA, "--id", shared["id"], *flags)
                    self.assertEqual(res.code, 4, res.err)
                    self.assertIn(f"{frozen['id']} is a source of CHG-001", res.err)
                    self.assertEqual(_project_manifest(PA), manifest_before)
            # ...and a --retire of the mutable row leaves the frozen row's pending version alone
            path = project_dir(PA, CLIENT) / ".sentinel" / "state" / "source_manifest.json"
            data = _project_manifest(PA)
            next(r for r in data["registry"] if r["id"] == frozen["id"])["pending_version_of"] = shared["id"]
            path.write_text(json.dumps(data), encoding="utf-8")  # a frozen candidate of the shared row, sealed by the close
            ok("sources", PA, "--id", shared["id"], "--retire", "--reason", "ya no aplica")
            self.assertEqual(next(r for r in _project_manifest(PA)["registry"] if r["id"] == frozen["id"])["pending_version_of"], shared["id"])
            ok("sources", PA, "--id", shared["id"], "--current")
            # the project row the closed change also listed has a project-folder path: still mutable
            ok("sources", PA, "--id", shared["id"], "--authority", "tech_lead")
            self.assertEqual(next(r for r in registry(PA) if r["id"] == shared["id"])["authority"], "tech_lead")


if __name__ == "__main__":
    unittest.main()
