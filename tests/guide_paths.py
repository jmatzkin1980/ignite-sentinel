"""Where each user-guide page lives, in one place.

Tests read the guide through these keys so a page move changes one line here, not every test.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "user_guide"

PAGES = {
    "index": GUIDE / "00-user-guide.md",
    "install": GUIDE / "02-install.md",
    "commands": GUIDE / "16-command-reference.md",
    "artifacts": GUIDE / "14-what-each-step-produces.md",
    "matrix": GUIDE / "15-flow-step-matrix.md",
    "memory": GUIDE / "17-traceability-and-memory.md",
    "security": GUIDE / "19-appendix-security-admin.md",
    "chat": GUIDE / "16-command-reference.md",
    "scenarios": GUIDE / "11-scenarios-project.md",
    "scenarios_change": GUIDE / "12-scenarios-change.md",
    "when_wrong": GUIDE / "13-when-something-went-wrong.md",
    "workflows": GUIDE / "07-open-a-change.md",
    "consolidate": GUIDE / "08-consolidate-and-deliver-a-change.md",
}

PAGES.update({
    "what_is": GUIDE / "01-what-is-ignite-sentinel.md",
    "first_project": GUIDE / "03-first-project.md",
    "request_to_brief": GUIDE / "04-from-request-to-brief.md",
    "brief_to_backlog": GUIDE / "05-from-brief-to-backlog.md",
    "deliver": GUIDE / "06-deliver-and-follow.md",
    "releases": GUIDE / "09-big-changes-in-releases.md",
    "new_source": GUIDE / "10-new-source-midway.md",
})


def page_text(key: str) -> str:
    """The text of one guide page, by its key in PAGES."""
    return PAGES[key].read_text(encoding="utf-8")


def expected_defect(defect_id: str):
    """Mark a test that pins the desired behaviour of a known defect (D-nn); the fixing task removes it."""
    import unittest

    def wrap(fn):
        fn.__doc__ = f"expected defect {defect_id}: {fn.__doc__ or fn.__name__}"
        fn.expected_defect_id = defect_id
        return unittest.expectedFailure(fn)
    return wrap


# IMP-439 (inc 9c) and IMP-441 (inc 9d): status of every defect id, kept in step with docs/evolution/inc9c-ledger.md (git-ignored).
# `tests/test_inc9c_ledger.py` fails when an `expected_defect` mark names an id that is `fixed` here.
INC9C_LEDGER = {
    "D-01": "fixed", "D-02": "fixed", "D-03": "fixed", "D-04": "fixed", "D-05": "fixed",
    "D-06": "fixed", "D-07": "fixed", "D-08": "fixed", "D-09": "fixed", "D-10": "fixed",
    "D-11": "fixed", "D-12": "fixed", "D-13": "documented", "D-14": "deferred", "D-15": "fixed",
    "D-15b": "deferred", "D-16": "fixed", "D-17": "fixed",
    # IMP-441 (0.44.0): the inc 9d defects, `open` until the task that fixes one says `fixed` (docs/evolution/inc9d-ledger.md)
    "D-18": "fixed", "D-19": "fixed", "D-20": "fixed", "D-21": "fixed", "D-22": "fixed", "D-23": "fixed", "D-24": "fixed",
    "D-25": "fixed", "D-26": "fixed", "D-27": "fixed", "D-28": "fixed", "D-29": "fixed", "D-30": "fixed", "D-31": "fixed",
    "D-32": "fixed", "D-33": "fixed", "D-34": "fixed", "D-35": "fixed", "D-36": "fixed", "D-37": "fixed", "D-38": "fixed",
    "D-39": "fixed", "D-40": "fixed", "D-41": "fixed", "D-42": "fixed", "D-43": "fixed", "D-44": "fixed", "D-45": "fixed",
    "D-46": "fixed", "D-47": "fixed",
    # IMP-448 (0.47.0, H28 axis 1): the disagreements of the single health result, `open` until the task that fixes one says `fixed`
    # (docs/evolution/h28-axis1-ledger.md). Task 12 closes the ledger: none stays `open`.
    "H28-01": "fixed", "H28-02": "fixed", "H28-03": "fixed", "H28-04": "fixed", "H28-05": "fixed", "H28-06": "fixed",
    "H28-07": "fixed", "H28-08": "fixed", "H28-09": "fixed", "H28-10": "fixed", "H28-11": "fixed", "H28-12": "fixed",
    # IMP-449 (0.48.0, H28 2a + 3b): `open` until the task that fixes one says `fixed` (docs/evolution/h28-2a3b-ledger.md)
    "H28-13": "fixed", "H28-14": "fixed",
    # IMP-450 (0.49.0, H28 2b + 2c): `open` until the task that fixes one says `fixed` (docs/evolution/h28-2b2c-ledger.md)
    "H28-15": "fixed", "H28-16": "fixed", "H28-17": "fixed", "H28-18": "fixed", "H28-19": "fixed", "H28-20": "fixed",
    # IMP-451 (0.50.0, H28 2d): one event prefix (`EVT-nnn`), old `CHG` ids still read, duplicated keys for one version.
    # `open` until the task that fixes one says `fixed` (docs/evolution/h28-2d-ledger.md). H28-21 change walk,
    # H28-22 project walk with backlog, H28-23 keys, H28-24 series in Spanish, H28-25 static guard (only changes.py numbers CHG), H28-26 0.47.0 workspace read today.
    "H28-21": "fixed", "H28-22": "fixed", "H28-23": "fixed", "H28-24": "fixed", "H28-25": "fixed", "H28-26": "fixed",
    # 0.52.0 (H29 independent review, critical correctness): `open` until the task that fixes one says `fixed`.
    # H29-01 SC-01 metric in synced evidence, H29-02 SC-02 re-answer keeps both versions, H29-03 SC-03 answer-form fields,
    # H29-04 SC-07 retired rule still in specs, H29-05 SC-08 change on change does not ask, H29-06 SC-11 replace on Windows.
    "H29-01": "fixed", "H29-02": "fixed", "H29-03": "fixed", "H29-04": "fixed", "H29-05": "fixed", "H29-06": "fixed",
    # 0.54.0 (H29 correction 2): H29-07 SC-04 gap answers vs extraction rows, H29-08 SC-06 decided values, H29-09 SC-10 /next placeholders,
    # H29-10 SC-10 English words, H29-11 CD-01 /maturity before /ingest, H29-12 CD-05 v2 brief readiness, H29-13 CD-06 --describe required,
    # H29-14 CD-08 unknown change language.
    # H29-10 ruling: the stored keys stay the canonical Spanish ones (`contradicciones`, `pedido`, `linea_de_base`, `diseno_nuevo`,
    # border `nuevo`/`pantalla`; a rename needs a migration, H29a may revisit); every input accepts the English alias and everything
    # printed for an English workspace uses the English word (`sentinel/core/words.py`). Border words already had English aliases
    # on input and an English display in the gaps template, so no border code changed.
    # H29-07 ruling: the `--change` path is out of scope (a change's gap answers and extraction rows sit in the change's own table with a
    # `Delta:` and are reconciled by its own questions; the project's requirements.md is where the two copies met and now ask).
    # H29-08 ruling: the `--change` path is out of scope (change resolution writes no decisions.md rows; a change keeps its answers in its own gaps).
    "H29-07": "fixed", "H29-08": "fixed", "H29-09": "fixed", "H29-10": "fixed", "H29-11": "fixed", "H29-12": "fixed",
    "H29-13": "fixed", "H29-14": "fixed",
    # H29a R-a (0.55.0): docs/evolution/h29a-ra-ledger.md
    # H29-15 golden /init tree + walk, H29-16 kind by folder, H29-17 unsorted + /sources --kind, H29-18 outside file without kind refused,
    # H29-19 SC-14, H29-20 SC-15, H29-21 retrieval by kind (Q07/Q08), H29-22 /migrate dry-run, H29-23 /migrate --apply,
    # H29-24 legacy guard, H29-25 answer snapshot, H29-26 in-place redaction and non-text, H29-27 client and _own,
    # H29-28 indexes + /status and /next, H29-29 /doctor and /health checks, H29-30 change material in 4_changes/.
    "H29-15": "fixed", "H29-16": "fixed", "H29-17": "fixed", "H29-18": "fixed", "H29-19": "fixed", "H29-20": "fixed",
    "H29-21": "fixed", "H29-22": "fixed", "H29-23": "fixed", "H29-24": "fixed", "H29-25": "fixed", "H29-26": "fixed",
    "H29-27": "fixed", "H29-28": "fixed", "H29-29": "fixed", "H29-30": "fixed",
}
