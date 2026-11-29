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
