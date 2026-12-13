"""IMP-437 (H27 inc 9b): the structure of the user guide is checked, not trusted.

README.md and `user_guide/*.md` must keep the shape the rewrite gave them: the pages exist in order, each
one opens with a request to the assistant, every documented command parses, every link and anchor resolves,
the counts match the registry, no internal ids leak and each scenario keeps its short form.
"""
from __future__ import annotations

import ast
import contextlib
import io
import re
import shlex
import unittest
from pathlib import Path
from urllib.parse import unquote

from sentinel.commands import BY_NAME, COMMANDS, VIEW_ARTIFACTS, build_parser

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "user_guide"
README = ROOT / "README.md"

PAGE_NAMES = [
    "00-user-guide.md",
    "01-what-is-ignite-sentinel.md",
    "02-install.md",
    "03-first-project.md",
    "04-from-request-to-brief.md",
    "05-from-brief-to-backlog.md",
    "06-deliver-and-follow.md",
    "07-open-a-change.md",
    "08-consolidate-and-deliver-a-change.md",
    "09-big-changes-in-releases.md",
    "10-new-source-midway.md",
    "11-scenarios-project.md",
    "12-scenarios-change.md",
    "13-when-something-went-wrong.md",
    "14-what-each-step-produces.md",
    "15-flow-step-matrix.md",
    "16-command-reference.md",
    "17-traceability-and-memory.md",
    "18-appendix-integrations.md",
    "19-appendix-security-admin.md",
    "20-appendix-customization-team.md",
]

FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
ASSISTANT = re.compile(
    r"(?i)\b(tell|ask|say to|write to|type to)\s+(the\s+)?assistant\b|\bask it like this\b")
COMMAND_LINE = re.compile(r"^\s*(?:sentinel\s+|python\s+-m\s+sentinel\s+)?/[a-z][\w-]*(?:\s|$)")
OUTPUT_LABEL = re.compile(r"(?i)\b(real results?|results?|outputs?|abridged)\b")
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)")


def pages() -> list[Path]:
    return [GUIDE / name for name in PAGE_NAMES]


def doc_files() -> list[Path]:
    return [README] + pages()


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").split("\n")


def prose_lines(path: Path):
    """(number, line) of every line outside fenced code blocks, fence lines excluded."""
    in_code = False
    for number, line in enumerate(read_lines(path), 1):
        if FENCE.match(line):
            in_code = not in_code
            continue
        if not in_code:
            yield number, line


def code_blocks(path: Path):
    """(start line, last prose line before the block, [(number, text)]) for every fenced block."""
    lines = read_lines(path)
    blocks, current, start = [], None, 0
    for number, line in enumerate(lines, 1):
        if FENCE.match(line):
            if current is None:
                current, start = [], number
            else:
                label = next((p.strip() for p in reversed(lines[: start - 1]) if p.strip()), "")
                blocks.append((start, label, current))
                current = None
            continue
        if current is not None:
            current.append((number, line))
    return blocks


def slug(heading: str) -> str:
    heading = re.sub(r"`", "", heading).strip().lower()
    heading = re.sub(r"[^\w\- ]", "", heading, flags=re.UNICODE)
    return heading.replace(" ", "-")


def anchors_of(path: Path) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    for _, line in prose_lines(path):
        match = HEADING.match(line)
        if match:
            base = slug(match.group(2))
            count = seen.get(base, 0)
            seen[base] = count + 1
            anchors.add(base if count == 0 else f"{base}-{count}")
        anchors.update(re.findall(r'<a\s+(?:name|id)="([^"]+)"', line))
    return anchors


def mcp_tool_names() -> set[str]:
    """The `sentinel_<tool>` functions of mcp.py, read without importing `mcp`."""
    tree = ast.parse((ROOT / "sentinel" / "mcp.py").read_text(encoding="utf-8"))
    return {node.name.removeprefix("sentinel_") for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name.startswith("sentinel_")}


class GuideStructureTests(unittest.TestCase):
    def test_pages_exist_in_order(self):
        self.assertTrue(README.is_file(), "README.md is missing")
        on_disk = sorted(path.name for path in GUIDE.glob("*.md"))
        self.assertEqual(on_disk, PAGE_NAMES, "user_guide/*.md differs from the planned page list")
        numbers = [int(name[:2]) for name in on_disk]
        self.assertEqual(numbers, list(range(len(PAGE_NAMES))), "page numbers are not 00..N without gaps")

    def test_every_page_opens_with_a_request(self):
        """Every page but the index (00) asks the assistant before its first command block."""
        failures = []
        for path in pages()[1:]:
            first_command = len(read_lines(path)) + 1
            for start, _, block in code_blocks(path):
                first = next((text for _, text in block if text.strip()), "")
                if COMMAND_LINE.match(first):
                    first_command = start
                    break
            head = [line for number, line in prose_lines(path) if number < first_command]
            if not any(ASSISTANT.search(line) for line in head):
                failures.append(f"{path.name}: no request to the assistant before line {first_command}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_every_documented_command_parses(self):
        parser = build_parser()
        failures, checked = [], 0
        for path in pages():
            for _, label, block in code_blocks(path):
                first = next((text for _, text in block if text.strip()), "")
                if not COMMAND_LINE.match(first):
                    continue  # prose, JSON, a policy text: not a command block
                if OUTPUT_LABEL.search(label):
                    continue  # the output of the commands above, not commands
                for number, text in block:
                    if not COMMAND_LINE.match(text) or text[:1].isspace():
                        continue  # continuation or output lines inside the block
                    command = text.strip()
                    if command.startswith(("/ignite-sentinel:", "/plugin")):
                        continue  # Claude Code commands, not Sentinel
                    if command.endswith(("\\", "&&", "|")):
                        continue  # a chain fragment
                    command = re.sub(r"^(sentinel\s+|python\s+-m\s+sentinel\s+)", "", command)
                    try:
                        argv = shlex.split(command)
                    except ValueError as error:
                        failures.append(f"{path.name}:{number}: {error}: {command[:100]}")
                        continue
                    argv[0] = argv[0].lstrip("/")
                    checked += 1
                    error_text = io.StringIO()
                    try:
                        with contextlib.redirect_stderr(error_text), contextlib.redirect_stdout(io.StringIO()):
                            parser.parse_args(argv)
                    except SystemExit:
                        reason = (error_text.getvalue().strip().splitlines() or ["exit"])[-1]
                        failures.append(f"{path.name}:{number}: {reason}: {command[:100]}")
        self.assertGreater(checked, 100, "the test found almost no commands: its block detection broke")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_internal_links_resolve(self):
        failures = []
        for path in doc_files():
            for number, line in prose_lines(path):
                for match in LINK.finditer(line):
                    target = match.group(1) or match.group(2)
                    if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("//"):
                        continue
                    file_part, _, fragment = target.partition("#")
                    dest = path if not file_part else (path.parent / unquote(file_part))
                    if not dest.exists():
                        failures.append(f"{path.name}:{number}: missing file: {target}")
                    elif fragment and dest.suffix == ".md" and fragment not in anchors_of(dest):
                        failures.append(f"{path.name}:{number}: missing anchor: {target}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_counts_match_the_registry(self):
        tool_names = mcp_tool_names()
        tools = len(tool_names)
        no_tool = {name for name, command in BY_NAME.items() if not command.mcp}
        # /setup can download; /knowledge is served by the kb_* tools, not by a mirror of the command (H29b R2)
        self.assertEqual(no_tool, {"setup", "knowledge"}, "the only commands without an MCP tool")
        with_tool = len(COMMANDS) - len(no_tool)
        self.assertIn("gap_elicitation", tool_names)
        self.assertGreaterEqual(tools - with_tool, 1, "every command with a tool has one, plus the tools with no command")
        expected = {
            "commands": {len(COMMANDS), with_tool},
            "tools": {tools},
            "views": {len(VIEW_ARTIFACTS)},
            "artifacts": {len(VIEW_ARTIFACTS)},
        }
        failures, cited = [], set()
        pattern = re.compile(r"(?<!last )(?<![\w.])(\d+) (?:MCP )?(commands|tools|views|artifacts)\b")
        for path in doc_files():
            for number, line in prose_lines(path):
                for match in pattern.finditer(line):
                    count, noun = int(match.group(1)), match.group(2)
                    cited.add((noun, count))
                    if count not in expected[noun]:
                        failures.append(f"{path.name}:{number}: '{match.group(0)}', the registry has "
                                        f"{sorted(expected[noun])}")
        self.assertEqual(failures, [], "\n".join(failures))
        self.assertIn(("commands", len(COMMANDS)), cited, "the guide never cites the command count")
        self.assertIn(("tools", tools), cited, "the guide never cites the MCP tool count")
        self.assertIn(("artifacts", len(VIEW_ARTIFACTS)), cited, "the guide never cites the view artifact count")

    def test_no_internal_ids_or_stale_versions(self):
        forbidden = [(re.compile(r"IMP-\d+"), "internal id"), (re.compile(r"\binc \d+\b"), "internal increment"),
                     (re.compile(r"(?<![\d.])0\.16\.1(?![\d.])"), "stale version 0.16.1")]
        failures = []
        for path in doc_files():
            for number, line in enumerate(read_lines(path), 1):
                for regex, why in forbidden:
                    for match in regex.finditer(line):
                        failures.append(f"{path.name}:{number}: {why}: {match.group(0)}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_each_scenario_has_the_short_form(self):
        """Each `## Scenario N:` and `## Situation:` of pages 11 and 12: a situation, what to ask, what comes out."""
        failures, found = [], 0
        for name in ("11-scenarios-project.md", "12-scenarios-change.md"):
            sections: list[tuple[int, str, list[str]]] = []
            for number, line in prose_lines(GUIDE / name):
                match = HEADING.match(line)
                if match and len(match.group(1)) == 2:
                    sections.append((number, match.group(2), []))
                elif match and sections:
                    sections[-1][2].append(match.group(2).lower())
            for number, title, subtitles in sections:
                if not re.match(r"(Scenario \d+|Situation):", title):
                    continue
                found += 1
                joined = " | ".join(subtitles)
                missing = []
                if "situation" not in joined:
                    missing.append("Situation")
                if "what to ask" not in joined:
                    missing.append("What to ask")
                if "what comes out" not in joined and "what you have now" not in joined:
                    missing.append("What comes out / What you have now")
                if missing:
                    failures.append(f"{name}:{number}: '{title}' lacks {', '.join(missing)} (has: {joined or 'none'})")
        self.assertGreater(found, 8, "the test found almost no scenarios: its heading detection broke")
        self.assertEqual(failures, [], "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
