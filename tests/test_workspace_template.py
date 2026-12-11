"""IMP-175 (E1): the versioned `workspaces/_template` scaffold is a single source
of truth with `WORKSPACE_DIRS` (what `/init` actually builds). Before this, three
definitions of the same tree drifted: `_template` had lost
`08_context_packs/requests`+`exports`, and `/doctor` checked a third partial subset.
"""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from sentinel.doctor import workspace_template_check
from sentinel.workspace import WORKSPACE_DIRS, WORKSPACE_GITIGNORE, ensure_workspace, ensure_workspace_rules_ignored
from sentinel.core import layout
from sentinel.core.paths import workspace_path

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "workspaces" / "_template"


class WorkspaceGitignore(unittest.TestCase):
    def test_init_writes_a_user_controlled_workspace_gitignore(self) -> None:
        # IMP-212: every workspace carries its own .gitignore so a user versioning
        # their project keeps reconstructible paths out of git while the matured
        # artifacts stay tracked. The public framework repo ignores workspaces/*
        # wholesale instead, so this file never contradicts that maintainer default.
        with tempfile.TemporaryDirectory() as tmp:
            base = ensure_workspace("GITIGN", root=Path(tmp))
            gitignore = base / layout.rel("workspace_gitignore")
            self.assertTrue(gitignore.exists())
            text = gitignore.read_text(encoding="utf-8")
            self.assertEqual(text, WORKSPACE_GITIGNORE)
            # H29a (spec section 2 rule 4) plus ruling R21: the release and change forms of views and synthetic data
            self.assertEqual([line for line in text.splitlines() if line and not line.startswith("#")],
                             [f"{layout.CACHE}/", layout.rel("views_dir", name="*.html"), f"{layout.rel('synthetic_dir')}/",
                              "**/3_deliverables/**/views/*.html", "**/3_deliverables/**/synthetic/"])

    def test_release_mirrors_and_the_memory_index_sit_in_the_ignored_cache(self) -> None:
        # IMP-361: the release mirror is a full workspace copy (raw sources included); H29a puts it, the memory
        # index and the themes under `.sentinel/cache/`, which one rule ignores.
        lines = WORKSPACE_GITIGNORE.splitlines()
        self.assertIn(f"{layout.CACHE}/", lines)
        for key in ("series_work_dir", "memory_dir", "themes_dir", "lock"):
            self.assertTrue(layout.rel(key).startswith(f"{layout.CACHE}/"), key)

    def test_git_applies_the_rules_to_the_paths_sentinel_writes(self) -> None:
        git = shutil.which("git")
        if not git:
            self.skipTest("git not installed")
        with tempfile.TemporaryDirectory() as tmp:
            base = ensure_workspace("GITIGN", root=Path(tmp))
            subprocess.run([git, "init", "-q", str(base)], check=True)

            def ignored(relative: str) -> bool:
                return subprocess.run(
                    [git, "-C", str(base), "check-ignore", "-q", "--no-index", relative], check=False
                ).returncode == 0

            for relative in (layout.rel("series_work_dir", name="r1/workspaces/_own/projects/GITIGN/" + layout.rel("raw_input", name="req.md")),
                             layout.rel("views_dir", name="prd.html"), layout.rel("memory_json"),
                             layout.rel("synthetic_dir", name="customers.csv"),
                             # IMP-361 / R21: release and change views and synthetic data embed client content
                             layout.rel("views_dir", release="r1", name="prd.html"),
                             layout.rel("views_dir", release="r1.2", name="backlog.html"),
                             layout.rel("views_dir", change="CHG-001", name="prd.html"),
                             layout.rel("views_dir", change="CHG-001", release="r1", name="prd.html"),
                             layout.rel("synthetic_dir", release="r1", name="customers.csv")):
                self.assertTrue(ignored(relative), relative)
            for relative in (layout.rel("prd", release="r1"), layout.rel("raw_input", name="req.md"), layout.rel("state"),
                             layout.rel("gaps"), layout.rel("brief")):
                self.assertFalse(ignored(relative), relative)

    def test_the_rules_ignore_every_view_and_synthetic_form(self) -> None:
        """R21: the literal forms the review pinned, through git itself (the user's own matcher)."""
        git = shutil.which("git")
        if not git:
            self.skipTest("git not installed")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            subprocess.run([git, "init", "-q", str(base)], check=True)
            (base / ".gitignore").write_text(WORKSPACE_GITIGNORE, encoding="utf-8")

            def ignored(relative: str) -> bool:
                return subprocess.run(
                    [git, "-C", str(base), "check-ignore", "-q", "--no-index", relative], check=False
                ).returncode == 0

            for relative in ("3_deliverables/views/x.html", "3_deliverables/releases/R1/views/x.html",
                             "3_deliverables/releases/R1.2/views/x.html", "4_changes/CHG-001/3_deliverables/views/x.html",
                             "4_changes/CHG-001/3_deliverables/releases/R1/views/x.html",
                             "3_deliverables/releases/R1/synthetic/", "3_deliverables/releases/R1/synthetic/data.csv"):
                self.assertTrue(ignored(relative), relative)
            self.assertFalse(ignored("3_deliverables/brief/project-brief.md"))

    def test_an_existing_workspace_gitignore_gets_the_missing_rules_once(self) -> None:
        old = (
            "memory.lancedb/\r\n08_context_packs/views/*.html\r\n3_deliverables/synthetic/\r\n"
            "# IMP-241: workspace-local themes (brand palettes, fonts) never enter git.\r\n.sentinel/\r\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = workspace_path("OLDIGN", Path(tmp))
            base.mkdir(parents=True)
            (base / layout.rel("workspace_gitignore")).write_bytes(old.encode("ascii"))
            ensure_workspace("OLDIGN", root=Path(tmp))
            raw = (base / layout.rel("workspace_gitignore")).read_bytes()
            self.assertTrue(raw.startswith(old.encode("ascii")))  # append-only
            self.assertTrue(raw.endswith(b".sentinel/cache/\r\n3_deliverables/views/*.html\r\n"
                                         b"**/3_deliverables/**/views/*.html\r\n**/3_deliverables/**/synthetic/\r\n"))  # the synthetic rule was there
            self.assertFalse(ensure_workspace_rules_ignored(base / layout.rel("workspace_gitignore")))  # idempotent
            self.assertEqual((base / layout.rel("workspace_gitignore")).read_bytes(), raw)

    def test_a_user_spelling_of_the_rule_is_respected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / layout.rel("workspace_gitignore")
            path.write_bytes(b"/.sentinel/cache\n")
            self.assertTrue(ensure_workspace_rules_ignored(path))
            self.assertEqual(path.read_bytes().count(b".sentinel/cache"), 1)
            self.assertIn(b"3_deliverables/views/*.html\n", path.read_bytes())


TEMPLATE_PROJECT = TEMPLATE / "projects" / "_project"


class TemplateMatchesWorkspaceDirs(unittest.TestCase):
    """H29a: the template is a client-shaped skeleton (`_template/projects/_project/`) with no client marker."""

    def test_template_tree_equals_workspace_dirs_exactly(self):
        present = {
            str(path.relative_to(TEMPLATE_PROJECT)).replace("\\", "/")
            for path in TEMPLATE_PROJECT.rglob("*")
            if path.is_dir()
        }
        self.assertEqual(present, set(WORKSPACE_DIRS))
        self.assertEqual(sorted(p.name for p in TEMPLATE.iterdir()), ["projects"])
        self.assertEqual(sorted(p.name for p in (TEMPLATE / "projects").iterdir()), ["_project"])
        self.assertFalse((TEMPLATE / layout.CLIENT_MARKER).exists())

    def test_every_template_dir_is_git_tracked(self):
        for relative in WORKSPACE_DIRS:
            self.assertTrue(
                (TEMPLATE_PROJECT / relative / ".gitkeep").exists(),
                f"{relative} has no .gitkeep so git would not track the empty dir",
            )


class WorkspaceTemplateDoctorCheck(unittest.TestCase):
    def test_repo_template_passes(self):
        self.assertEqual(workspace_template_check(REPO)["status"], "PASS")

    def test_missing_dir_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "workspaces" / "_template" / "projects" / "_project"
            for relative in WORKSPACE_DIRS[:-1]:  # omit the last dir on purpose
                (base / relative).mkdir(parents=True, exist_ok=True)
            check = workspace_template_check(root)
            self.assertEqual(check["status"], "FAIL")
            self.assertIn(WORKSPACE_DIRS[-1], check["detail"])

    def test_a_template_with_a_client_marker_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in WORKSPACE_DIRS:
                (root / "workspaces" / "_template" / "projects" / "_project" / relative).mkdir(parents=True, exist_ok=True)
            marker = root / "workspaces" / "_template" / layout.CLIENT_MARKER
            marker.parent.mkdir(parents=True)
            marker.write_text("{}", encoding="utf-8")
            check = workspace_template_check(root)
            self.assertEqual(check["status"], "FAIL")
            self.assertIn("client.json", check["detail"])

    def test_absent_template_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = workspace_template_check(Path(tmp))
            self.assertEqual(check["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
