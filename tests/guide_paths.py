"""Where each user-guide page lives, in one place.

Tests read the guide through these keys so a page move changes one line here, not every test.
The pages under ``_old`` are the ones still to be split into the new structure.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "user_guide"

PAGES = {
    "index": GUIDE / "_old" / "00-user-guide.md",
    "install": GUIDE / "02-install.md",
    "commands": GUIDE / "16-command-reference.md",
    "artifacts": GUIDE / "14-what-each-step-produces.md",
    "matrix": GUIDE / "15-flow-step-matrix.md",
    "memory": GUIDE / "17-traceability-and-memory.md",
    "security": GUIDE / "19-appendix-security-admin.md",
    "chat": GUIDE / "_old" / "11-chat-commands.md",
    "scenarios": GUIDE / "_old" / "12-scenarios.md",
    "workflows": GUIDE / "_old" / "03-workflows.md",
}
