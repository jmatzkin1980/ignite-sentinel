"""IMP-439 (task 2): a few semantic tests that no single command test sees.

Four families, all across commands and languages:

- `TestFieldConsistency`: `/status`, `/next`, `/health` and `/validate` do not contradict each other at the checkpoints of
  every guide scenario, and no command prints a `CHG-nnn` as an open change when there is none.
- `TestLanguageParity`: the same request and answers in English and Spanish (`*_en.md` / `*_es.md` in `fixtures/inc9b`) give
  the same structure: gaps, blockers, rewritten brief places, units, stories and the `/next` key. Texts may differ.
- `TestStoryQuality`: the stories of `04_backlog/US-*.md` (project in en and es, change in en) read as a person would write them.
- `TestRefusalLanguage`: a refusal comes out in the language of the workspace, in both directions.

Reuse: the change checkpoints are the snapshots of `tests.test_guide_scenarios_change` (chain, series, project series), the
project steps are those of `tests.test_guide_scenarios_project`. A test that fails today pins the wanted behaviour with
`@expected_defect("D-nn")`; the task that fixes the defect removes the mark.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests import test_guide_scenarios_change as C
from tests import test_guide_scenarios_project as GP
from tests.change_inc8b_flow import isolated_flow
from sentinel.core import layout
from sentinel.story_ids import all_story_paths
from sentinel.core.paths import workspace_path

PID = GP.P
FX = GP.FX
_OLD_BACKEND = None
_ROOT: Path | None = None


def setUpModule() -> None:
    global _OLD_BACKEND
    _OLD_BACKEND = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    global _ROOT
    if _OLD_BACKEND is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD_BACKEND
    if _ROOT is not None:
        shutil.rmtree(_ROOT, ignore_errors=True)
    _ROOT = None
    _PROJECTS.clear()
    _PROBES.clear()


def root() -> Path:
    global _ROOT
    if _ROOT is None:
        _ROOT = Path(tempfile.mkdtemp(prefix="sentinel_consistency_"))
    return _ROOT


def _release_change_module_tmp() -> None:
    """The change checkpoints live in the change module's temp folder; if this module made them, it removes them."""
    if C._TMP is not None:
        shutil.rmtree(C._TMP, ignore_errors=True)


def change_checkpoint(name: str) -> Path:
    """A snapshot of the change module: builds the run it comes from the first time (cached by that module)."""
    if name in ("snap_inventory", "snap_final", "snap_done"):
        C.chain()
    elif name == "snap_series_end":
        C.change_series()
    elif name == "snap_pseries_end":
        C.project_series()
    atexit.register(_release_change_module_tmp)
    return C.tmp_root() / name


# ---------------------------------------------------------------------------------------------------------------------
# Runs and probes
# ---------------------------------------------------------------------------------------------------------------------
def cli(*argv: str) -> GP.Res:
    return GP.cli(*argv)


def ok(*argv: str) -> GP.Res:
    return GP.ok(*argv)


REQUEST = {"en": ("request_alta_en.md", "answers_alta_en.md"), "es": ("request_alta_es.md", "answers_alta_es.md")}
_PROJECTS: dict[str, dict] = {}


def project(lang: str) -> dict:
    """The made-up ALTA_PROV project in `lang`, built once: checkpoints `ingest`, `resolved`, `backlog`, `quality`, `stale`
    (folders to copy) and the facts the parity test compares."""
    if lang in _PROJECTS:
        return _PROJECTS[lang]
    work = root() / f"project_{lang}"
    work.mkdir()
    request, answers = REQUEST[lang]
    found: dict = {"dirs": {}, "facts": {}}

    def mark(name: str) -> None:
        target = root() / f"project_{lang}_{name}"
        shutil.copytree(work, target)
        found["dirs"][name] = target

    with isolated_flow(work):
        GP.stage([request, answers])
        ok("init", PID)
        found["facts"]["ru"] = ok("ingest", PID, "--source", f"input/{request}").json["requirement_unit_ids"]
        found["facts"]["gaps_after_ingest"] = _counts(ok("status", PID).json["gap_counts"])
        mark("ingest")
        ok("brief", PID, "--profile", "UI", "--genesis", "greenfield")
        resolved = ok("resolve-gaps", PID, "--source", f"input/{answers}").json
        found["facts"]["rewritten_places"] = resolved["brief_v2"]["rewritten_places"]
        found["facts"]["gaps_after_answers"] = _counts(resolved["gap_counts"])
        mark("resolved")
        ok("specs", PID)
        ok("backlog", PID)
        mark("backlog")
        ok("quality", PID)
        mark("quality")
        ok("story-status", PID, "--story", "US-001", "--set", "Stale")
        mark("stale")
    ws = workspace_path(PID, found["dirs"]["quality"])
    found["facts"]["units"] = sorted(p.name for p in (layout.artifact_path(ws, "units_dir")).glob("SPEC-U-*.md"))
    found["facts"]["stories"] = sorted(p.name for p in (layout.artifact_path(ws, "backlog_dir")).glob("US-*.md"))
    _PROJECTS[lang] = found
    return found


def _counts(counts: dict) -> dict:
    return {key: counts[key] for key in ("open", "closed", "blocking_open", "total")}


_PROBES: dict[tuple, dict] = {}


def probe(source: Path, label: str, cid: str | None = None) -> dict:
    """Run `/status`, `/next`, `/health` and `/validate` on a copy of `source` (`/status` before `/health`, as a reader would)."""
    key = (str(source), cid)
    if key in _PROBES:
        return _PROBES[key]
    work = Path(tempfile.mkdtemp(prefix=f"probe_{label}_", dir=root())) / "ws"
    shutil.copytree(source, work)
    flag = ["--change", cid] if cid else []
    with isolated_flow(work):
        runs = {"status": cli("status", PID, *flag), "next": cli("next", PID, *flag),
                "health": cli("health", PID), "validate": cli("validate", PID, *flag)}
    out = {"label": label, "dir": work, "cid": cid, "runs": runs}
    for name, res in runs.items():
        try:
            out[name] = res.json
        except ValueError:  # a refusal prints no JSON; the guard test names it
            out[name] = {}
        out[name + "_code"] = res.code
        out[name + "_err"] = res.err[-300:]
    _PROBES[key] = out
    return out


def checkpoints() -> list[tuple[str, dict]]:
    """Every guide scenario, at its checkpoints: project (en, es), change, series of a change, closed release, changes only."""
    points: list[tuple[str, dict]] = []
    for lang in ("en", "es"):
        built = project(lang)
        for name in ("ingest", "resolved", "backlog", "quality", "stale"):
            points.append((f"project-{lang}:{name}", probe(built["dirs"][name], f"{lang}_{name}")))
    cid = C.chain().facts["cid"]
    for name in ("snap_inventory", "snap_final", "snap_done"):
        points.append((f"change-only:{name}", probe(change_checkpoint(name), name, cid)))
    series_cid = C.chain().facts["cid"]
    points.append(("change-series:closed", probe(change_checkpoint("snap_series_end"), "series_end", series_cid)))
    points.append(("project-series:r1-closed", probe(change_checkpoint("snap_pseries_end"), "pseries_end")))
    # the project-level commands in a workspace that only holds a change (no --change)
    points.append(("change-only:project-level", probe(change_checkpoint("snap_final"), "final_plain")))
    return points


# ---------------------------------------------------------------------------------------------------------------------
# What "agree" means
# ---------------------------------------------------------------------------------------------------------------------
# a `/next` key that needs a phase: the key names a step that only exists after the phase that produced its input
NEXT_NEEDS_PHASE = {
    "handoff": {"quality_completed"},
    "quality": {"backlog_completed", "quality_completed"},
    "backlog": {"specs_completed", "backlog_completed", "quality_completed"},
}


def disagreements(point: dict) -> list[str]:
    """What `/status`, `/next`, `/health` and `/validate` say that cannot all be true at once."""
    found: list[str] = []
    status, nxt, health, validate = point["status"], point["next"], point["health"], point["validate"]
    shown = health["verdict"]
    if status.get("health") not in (None, shown):
        found.append(f"/status says health {status['health']} but /health says {shown}")
    action = status.get("next_action") or status.get("verdict", {}).get("next_step") or {}
    if action.get("key") not in (None, nxt["key"]):
        found.append(f"/status says the next step is {action['key']} but /next says {nxt['key']}")
    phase = status.get("phase")
    if phase and nxt["key"] in NEXT_NEEDS_PHASE and phase not in NEXT_NEEDS_PHASE[nxt["key"]]:
        found.append(f"/next says {nxt['key']} but the phase is {phase}")
    if nxt["key"] == "ingest" and phase not in (None, "initialized"):
        found.append(f"/next says ingest but the phase is {phase}")
    if phase == "initialized" and nxt["key"] != "ingest" and not open_changes(point["dir"]):
        found.append(f"the phase is initialized but /next says {nxt['key']}")
    text = str(nxt.get("text", ""))
    if shown == "CLEAN" and (nxt["key"] == "health" or re.search(r"\bDIRTY\b", text)):
        found.append("/next talks about a DIRTY project but /health says CLEAN")
    if shown == "DIRTY" and re.search(r"\bCLEAN\b", text):
        found.append("/next calls the project CLEAN but /health says DIRTY")
    return found


def validate_hides_health(point: dict) -> list[str]:
    """`/validate` does not name a blocker `/health` lists (open blocking gaps, a Stale story...) with its next step.

    D-17: the verdict stays "the artifacts are well formed"; the blockers are the `health_blockers` field and one warning each.
    """
    health, validate = point["health"], point["validate"]
    found: list[str] = []
    listed = {item["finding"]: item for item in validate.get("health_blockers", [])}
    for finding in health.get("findings", []):
        item = listed.get(finding)
        warned = [w for w in validate.get("warnings", []) if finding in w and ("Next step: " in w or "Próximo paso: " in w)]  # IMP-441 (D-45)
        if not item or not item.get("next_step") or not warned:
            found.append(f"/health lists {finding!r} but /validate does not name it with a next step")
    return found


CHG_ID = re.compile(r"(?<![A-Z-])CHG-\d+")


def open_changes(directory: Path) -> set[str]:
    """The changes a workspace really has: one folder per change (v2 `4_changes/`; 0.5x `01_discovery` or `02_requirements`)."""
    base = workspace_path(PID, directory)
    found: set[str] = set()
    folders = (layout.DOORS[3],) if layout.ACTIVE == "v2" else (layout.rel("discovery_dir"), layout.rel("requirements_dir"))
    for folder in folders:
        if (base / folder).is_dir():
            found.update(path.name for path in (base / folder).iterdir() if re.fullmatch(r"CHG-\d+", path.name))
    return found


def change_ids_shown(res: GP.Res) -> set[str]:
    """`CHG-nnn` printed as a change by a command (the `GAP-CHG-nnn` of a late change is a gap id, not a change)."""
    return set(CHG_ID.findall(res.out + res.err))


class TestFieldConsistency(unittest.TestCase):
    def test_every_checkpoint_answers(self) -> None:
        """Guard for the expected failures below: no checkpoint fails for a reason other than what it pins."""
        names = [name for name, _ in checkpoints()]
        self.assertEqual(len(names), 16, names)
        for name, point in checkpoints():
            for command in ("status", "next", "health"):
                self.assertEqual(point[command + "_code"], 0,
                                 f"{name}: /{command} exited {point[command + '_code']}: {point[command + '_err']}")
                self.assertTrue(point[command], f"{name}: /{command} printed no JSON")

    def test_status_next_health_validate_agree(self) -> None:
        """D-06: at every checkpoint of every scenario `/status`, `/next` and `/health` tell the same story (the `/validate`
        clause is its own test, D-17)."""
        problems = {name: found for name, point in checkpoints() if (found := disagreements(point))}
        self.assertEqual(problems, {})

    def test_validate_names_every_health_blocker(self) -> None:
        """D-17: `/validate` keeps VALID for well-formed artifacts and names each blocker of `/health` with its next step."""
        problems = {name: found for name, point in checkpoints() if (found := validate_hides_health(point))}
        self.assertEqual(problems, {})
        blocked = [point for _, point in checkpoints() if point["health"].get("findings")]
        self.assertTrue(blocked, "no checkpoint has a health blocker: the test would prove nothing")
        for point in blocked:
            self.assertEqual(point["validate"]["verdict"], "VALID", point["label"])  # the verdict is not the blockers

    def test_status_changes_only_workspace_with_finished_change(self) -> None:
        """D-06: `/status P` (no `--change`) in a workspace that only holds a finished change does not report project gates
        the workspace has no project for (`story_dor` FAILING, development certainty)."""
        point = probe(change_checkpoint("snap_done"), "done_plain")
        verdict = point["status"]["verdict"]
        gates = {gate["gate"]: gate["state"] for gate in verdict["gate_matrix"]}
        self.assertNotEqual(gates.get("story_dor"), "FAILING", verdict["gate_matrix"])
        self.assertFalse([w for w in verdict["warnings"] if "NOT_READY_OPEN_UNCERTAINTY" in w], verdict["warnings"])

    def test_change_id_only_when_change_exists(self) -> None:
        """D-08: a command never prints a CHG-nnn as a change when the workspace has no open change with that id."""
        built = project("en")
        work = root() / "chg_ghost"
        shutil.copytree(built["dirs"]["quality"], work)
        shutil.copy(FX / "minutes_committee_en.md", work / "input" / "minutes_committee_en.md")
        shutil.copy(FX / "feedback_alta_en.json", work / "input" / "feedback_alta_en.json")
        for name in ("answers_alta_round2_en.md", "refinement_alta_en.json"):  # D-40: the project's two other event commands
            shutil.copy(FX / name, work / "input" / name)
        ghosts: dict[str, set[str]] = {}
        with isolated_flow(work):
            commands = {
                "refine-backlog": ["refine-backlog", PID, "--source", "input/refinement_alta_en.json"],
                "resolve-gaps": ["resolve-gaps", PID, "--source", "input/answers_alta_round2_en.md"],
                "story-status": ["story-status", PID, "--story", "US-001", "--set", "Ready"],
                "implementation-feedback": ["implementation-feedback", PID, "--source", "input/feedback_alta_en.json"],
                "sync": ["sync", PID, "--source", "input/minutes_committee_en.md", "--kind", "meetings"],
                "status": ["status", PID],
                "next": ["next", PID],
            }
            for name, argv in commands.items():
                res = cli(*argv)
                self.assertEqual(res.code, 0, f"{name}: {res.err[-300:]}")
                ghosts[name] = change_ids_shown(res) - open_changes(work)
        # the same rule on every checkpoint: what /status and /next print about a change is a change the workspace holds
        for name, point in checkpoints():
            for command in ("status", "next"):
                extra = change_ids_shown(point["runs"][command]) - open_changes(point["dir"])
                if extra:
                    ghosts[f"{name}/{command}"] = extra
        self.assertEqual({key: value for key, value in ghosts.items() if value}, {})


# ---------------------------------------------------------------------------------------------------------------------
# Language parity
# ---------------------------------------------------------------------------------------------------------------------
class TestLanguageParity(unittest.TestCase):
    """The same request and answers in `*_en.md` and `*_es.md` (a faithful translation, same facts) give the same structure."""

    def test_the_parallel_fixtures_say_the_same_things(self) -> None:
        """The pair is a translation: same headings, same number of answers, same gap ids and decision statuses."""
        for left, right in (("request_alta_en.md", "request_alta_es.md"), ("answers_alta_en.md", "answers_alta_es.md")):
            en, es = (FX / left).read_text(encoding="utf-8"), (FX / right).read_text(encoding="utf-8")
            self.assertEqual(len(en.strip().splitlines()), len(es.strip().splitlines()), (left, right))
            self.assertEqual(re.findall(r"GAP-[A-Z-]+", en), re.findall(r"GAP-[A-Z-]+", es))
            self.assertEqual(re.findall(r"Decision status: \w+", en), re.findall(r"Decision status: \w+", es))
        self.assertEqual(project("en")["facts"]["gaps_after_answers"]["closed"], 2)
        self.assertEqual(project("es")["facts"]["gaps_after_answers"]["closed"], 2)

    def test_same_gaps_and_blockers(self) -> None:
        """Same number of gaps and of blocking gaps after `/ingest` and after the answers."""
        en, es = project("en")["facts"], project("es")["facts"]
        self.assertEqual(es["gaps_after_ingest"], en["gaps_after_ingest"])
        self.assertEqual(es["gaps_after_answers"], en["gaps_after_answers"])

    def test_same_places_of_the_brief_are_rewritten(self) -> None:
        """D-07: the same answers rewrite the same places of the brief (today six in Spanish, two in English)."""
        en, es = project("en")["facts"], project("es")["facts"]
        self.assertEqual(es["rewritten_places"], en["rewritten_places"])

    def test_same_requirement_units_after_ingest(self) -> None:
        """D-16: the same request gives the same number of requirement units (an accented trigger like "Métrica" is missed)."""
        en, es = project("en")["facts"], project("es")["facts"]
        self.assertEqual(len(es["ru"]), len(en["ru"]))

    def test_same_spec_units_and_stories(self) -> None:
        """Same number of spec units and of stories in the backlog."""
        en, es = project("en")["facts"], project("es")["facts"]
        self.assertEqual((len(es["units"]), len(es["stories"])), (len(en["units"]), len(en["stories"])))

    def test_same_next_key_at_every_checkpoint(self) -> None:
        """The `/next` key is the same at every point of the same sequence."""
        keys = {lang: [probe(project(lang)["dirs"][name], f"{lang}_{name}")["next"]["key"]
                       for name in ("ingest", "resolved", "backlog", "quality", "stale")] for lang in ("en", "es")}
        self.assertEqual(keys["es"], keys["en"])


# ---------------------------------------------------------------------------------------------------------------------
# Story quality
# ---------------------------------------------------------------------------------------------------------------------
TITLE = re.compile(r"^# (US-\d+) - (?:(SPEC-U-\d+) - )?(?:[^:\n]{1,60}: )?(.*)$", re.M)
STOCK_BENEFIT = ("the confirmed capability can be planned", "la capacidad confirmada se puede planificar")
SPANISH_HEADING_WORDS = re.compile(r"\b(Historia|Criterios|Aceptación|Contexto|Lente|Descripción|Dependencias|Capacidad)\b")
SPANISH_STORY = re.compile(r"\b(Como|quiero|para que)\b")
ENGLISH_STORY = re.compile(r"\b(As|I want to|so that)\b")


def stories(directory: Path) -> list[dict]:
    """Each `US-*.md` of the backlog with its title, its story sentence and the text of the unit it comes from."""
    base = workspace_path(PID, directory)
    found = []
    for path in all_story_paths(base):  # R-b: the stories of an open change sit in its own folder
        text = path.read_text(encoding="utf-8")
        title = TITLE.search(text)
        sentence = re.search(r"## User Story\s+(.+?)\n\s*\n", text, re.S)
        if not title or not sentence:
            continue
        unit_id = title.group(2) or (re.search(r"^source_unit: (SPEC-U-\d+)", text, re.M) or [None, ""])[1]
        unit = next(iter((layout.artifact_path(base, "specs_dir")).rglob(f"{unit_id}.md")), None) if unit_id else None
        found.append({"id": title.group(1), "title": title.group(3), "sentence": " ".join(sentence.group(1).split()),
                      "text": text, "unit": unit.read_text(encoding="utf-8") if unit else ""})
    return found


def story_sets() -> dict[str, list[dict]]:
    """Project stories in en and es, and the stories of the change of the guide (en)."""
    return {"project-en": stories(project("en")["dirs"]["quality"]), "project-es": stories(project("es")["dirs"]["quality"]),
            "change-en": stories(change_checkpoint("snap_done"))}


class TestStoryQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sets = story_sets()

    def test_the_sets_are_not_empty(self) -> None:
        for name, items in self.sets.items():
            self.assertTrue(items, f"{name}: no story was found to check")

    def test_no_dangling_pronoun(self) -> None:
        """D-09: "I want to send it to ..." / "quiero enviarla a ...": the pronoun has no antecedent in the sentence."""
        bad = {f"{name}/{s['id']}": s["sentence"] for name, items in self.sets.items() for s in items
               if re.search(r"\bwant to \w+ (it|them)\b", s["sentence"]) or re.search(r"\bquiero \w+(la|lo|las|los)\b", s["sentence"])}
        self.assertEqual(bad, {})

    def test_no_filler_benefit(self) -> None:
        """D-09 (owner decision): no confirmed benefit means no "so that / para que" clause, not a stock phrase."""
        bad = {}
        for name, items in self.sets.items():
            for s in items:
                lowered = s["sentence"].lower()
                if any(phrase in lowered for phrase in STOCK_BENEFIT):
                    bad[f"{name}/{s['id']}"] = s["sentence"]
                if name.startswith("project") and re.search(r"\b(so that|para que)\b", lowered):
                    bad[f"{name}/{s['id']}"] = s["sentence"]  # the fixtures confirm no benefit
        self.assertEqual(bad, {})

    def test_title_cut_on_word_boundary(self) -> None:
        """D-09: a cut title ends with an ellipsis or at a whole word of the unit it comes from, never mid-word."""
        bad = {}
        for name, items in self.sets.items():
            for s in items:
                title = s["title"].strip()
                if title.endswith(("…", "...")):
                    continue
                at = s["unit"].lower().find(title.lower())
                if at == -1:
                    continue  # the title is not a plain cut of the unit text: nothing to compare against
                end = at + len(title)
                if end < len(s["unit"]) and s["unit"][end].isalnum():
                    bad[f"{name}/{s['id']}"] = title
        self.assertEqual(bad, {})

    def test_single_language(self) -> None:
        """D-10 guard: the story phrase is in the language of the workspace and an `en` story has no fixed Spanish title.
        (The section titles of a Spanish story are English templates today: observed, not pinned.)"""
        bad = {}
        for name, items in self.sets.items():
            for s in items:
                headings = " ".join(line for line in s["text"].splitlines() if line.startswith("#"))
                if name.endswith("en"):
                    if SPANISH_HEADING_WORDS.search(headings) or SPANISH_STORY.search(s["sentence"]):
                        bad[f"{name}/{s['id']}"] = headings + " | " + s["sentence"]
                elif ENGLISH_STORY.search(s["sentence"]):
                    bad[f"{name}/{s['id']}"] = s["sentence"]
        self.assertEqual(bad, {})

    def test_actor_is_not_a_bare_placeholder(self) -> None:
        """D-09: a change story is written for a role of the request, not for the placeholder `user`."""
        bad = {f"{name}/{s['id']}": s["sentence"] for name, items in self.sets.items() for s in items
               if re.match(r"(As|Como) (a |an |el |la )?(user|usuario)\b", s["sentence"])}
        self.assertEqual(bad, {})


# ---------------------------------------------------------------------------------------------------------------------
# Language of the refusals
# ---------------------------------------------------------------------------------------------------------------------
ES_WORDS = {"el", "la", "los", "las", "de", "del", "que", "se", "con", "para", "una", "un", "por", "debe", "falta", "antes",
            "corré", "corra", "cargá", "primero", "solo", "sólo", "existe", "no", "pasos", "paso", "es", "está", "hay", "usá"}
EN_WORDS = {"the", "is", "not", "to", "run", "with", "for", "an", "of", "must", "before", "needs", "first", "only", "does",
            "exist", "was", "are", "use", "has", "have", "which", "this", "next", "step"}


def language_of(text: str) -> str:
    """"en" or "es" by function words (ids, commands and file names carry no weight); "?" when it cannot tell."""
    words = re.findall(r"[a-záéíóúñ]+", re.sub(r"[`/\\][^\s]*", " ", text.lower()))
    es, en = sum(w in ES_WORDS and w not in ("no", "es") for w in words), sum(w in EN_WORDS for w in words)
    return "es" if es > en else "en" if en > es else "?"


def refusal_cases(folder: str, workdir: Path) -> dict[str, list[str]]:
    return {
        "unknown-change": ["status", PID, "--change", "CHG-099"],
        "unknown-change-next": ["next", PID, "--change", "CHG-099"],
        "story-id": ["story-status", PID, "--story", "US-099", "--set", "Ready"],
        "ingest-folder": ["ingest", PID, "--source", folder],
        "export-release-guide-change": ["export", PID, "--artifact", "release-guide", "--change", "CHG-099"],
    }


class TestRefusalLanguage(unittest.TestCase):
    def test_refusals_follow_workspace_language(self) -> None:
        """D-11: each refusal is in the language of the workspace, in both directions (English and Spanish)."""
        wrong: dict[str, str] = {}
        for lang in ("en", "es"):
            work = root() / f"refusals_{lang}"
            shutil.copytree(project(lang)["dirs"]["quality"], work)
            (work / "input" / "a_folder").mkdir(exist_ok=True)
            with isolated_flow(work):
                for name, argv in refusal_cases("input/a_folder", work).items():
                    res = cli(*argv)
                    if res.code == 0:
                        wrong[f"{lang}/{name}"] = "was not refused"
                        continue
                    seen = language_of(res.err)
                    if seen not in (lang, "?"):
                        wrong[f"{lang}/{name}"] = f"in {seen}: {res.err.strip().splitlines()[0][:140]}"
        self.assertEqual(wrong, {})

    def test_next_change_placeholders_follow_workspace_language(self) -> None:
        """D-11: in an English workspace the `/next --change` text never shows the Spanish placeholders ARCHIVO, TIPO, NOMBRE."""
        texts = {key: step.json.get("text", "") for key, step in C.chain().steps.items() if key.startswith("next")}
        texts.update({key: step.json.get("text", "") for key, step in C.change_series().steps.items() if key.startswith("next")})
        bad = {key: text[:160] for key, text in texts.items() if re.search(r"\b(ARCHIVO|TIPO|NOMBRE)\b", text)}
        self.assertEqual(bad, {})


if __name__ == "__main__":
    unittest.main()
