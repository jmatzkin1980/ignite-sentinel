"""IMP-179: deterministic governed-artifact deny, enforced on every surface.

A governed artifact (gaps.md, requirements.md, project-brief.md, the PRD, specs and
backlog Markdown — sentinel.governed_artifacts, IMP-343) may be mutated only
through its owning command (invariant #1). This denies a hand
Write/Edit at the tool boundary. The decision logic lives once in
sentinel.hooks_logic and is enforced by the Codex hook (block), the Claude
PreToolUse command hook (deny), and the Kilo `permission.edit` deny rules — these
guards must protect the same set. Reads and the CLI itself are never blocked.

IMP-235 caveat, worth stating because this file used to over-claim: the two hooks
are deterministic code we run, so their enforcement is proven here. Kilo's side is
vendor config — this asserts the rule is *declared* in the shape Kilo publishes;
that Kilo honours it is confirmed by observing the editor, not by this test.
"""

import json
import re
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

from sentinel import hooks_logic
from sentinel.hooks_logic import GOVERNED_ARTIFACT_GLOBS, governed_artifact_deny_reason, is_governed_artifact
from sentinel.core import layout

REPO = Path(__file__).resolve().parents[1]
CLAUDE_HOOK = REPO / ".claude" / "hooks" / "deny-governed-artifact-write.py"
CLAUDE_SETTINGS = REPO / ".claude" / "settings.json"
KILO_CONFIG = REPO / "kilo.jsonc"
VERIFIER = REPO / ".claude" / "agents" / "ignite-verifier.md"
VERIFIER_EXAMPLE = REPO / ".claude" / "hooks" / "verify-governed-artifact.example.json"

GOVERNED_SAMPLES = [
    f"workspaces/DEMO/{layout.rel('brief')}",
    f"workspaces/DEMO/{layout.rel('prd')}",
    f"workspaces/DEMO/{layout.rel('specs')}",
    f"workspaces/DEMO/{layout.rel('backlog_board')}",
    f"workspaces/DEMO/{layout.rel('backlog_item', name='US-001')}",
    "C:\\dev\\repo\\workspaces\\DEMO\\" + layout.rel("prd").replace("/", "\\"),  # windows separators
    # IMP-343: the gap list and the requirement register are command-owned too.
    f"workspaces/DEMO/{layout.rel('gaps')}",
    f"workspaces/DEMO/{layout.rel('requirements')}",
    "C:\\dev\\repo\\workspaces\\DEMO\\" + layout.rel("gaps").replace("/", "\\"),
]
# IMP-343: what the BA or the agent must still be able to write: raw drops,
# answer files and the JSON payloads that commands read with --source/--analysis.
BA_INPUT_SAMPLES = [
    f"workspaces/DEMO/{layout.rel('raw_input', name='client_answers.md')}",
    f"workspaces/DEMO/{layout.rel('answers_dir', name='answers.md')}",
    f"workspaces/DEMO/{layout.rel('discovery_dir', name='gap_responses.md')}",
    f"workspaces/DEMO/{layout.rel('discovery_dir', name='analysis.json')}",
    f"workspaces/DEMO/{layout.rel('raw_interactions', name='gap-answers.md')}",
    "input/interactions/gap-answers.md",
    "input/client_requirement/gap_responses.md",
    "input/composition.json",
    "input/change-analysis.json",
    "input/self-review.json",
]
NOT_GOVERNED_SAMPLES = BA_INPUT_SAMPLES + [
    f"workspaces/DEMO/{layout.rel('discovery_dir', name='gaps_old.md')}",
    f"workspaces/DEMO/{layout.rel('requirements_dir', name='other.md')}",
    f"workspaces/DEMO/{layout.rel('units_dir', name='SPEC-U-001.md')}",  # nested, not top-level 03_specs/*.md
    "sentinel/cli.py",
    "README.md",
    "input/client_requirement/raw.md",
]


class GovernedArtifactMatch(unittest.TestCase):
    def test_governed_samples_match(self):
        for path in GOVERNED_SAMPLES:
            self.assertTrue(is_governed_artifact(path), f"should be governed: {path}")

    def test_non_governed_samples_do_not_match(self):
        for path in NOT_GOVERNED_SAMPLES:
            self.assertFalse(is_governed_artifact(path), f"should not be governed: {path}")


class GovernedArtifactDenyDecision(unittest.TestCase):
    def test_mutating_tool_on_governed_artifact_denies(self):
        for tool in ("Write", "Edit", "MultiEdit", "apply_patch", "write_to_file"):
            self.assertIsNotNone(
                governed_artifact_deny_reason(tool, GOVERNED_SAMPLES[0]),
                f"{tool} on a governed artifact must be denied",
            )

    def test_read_tools_are_allowed(self):
        for tool in ("Read", "Grep", "Glob", "view", ""):
            self.assertIsNone(
                governed_artifact_deny_reason(tool, GOVERNED_SAMPLES[0]),
                f"{tool!r} must never be denied (reads and unknown tools fail open)",
            )

    def test_mutating_tool_on_non_governed_path_is_allowed(self):
        self.assertIsNone(governed_artifact_deny_reason("Write", "sentinel/cli.py"))

    def test_codex_hook_blocks_governed_write(self):
        decision = hooks_logic.pre_tool_use_decision("Write", {"path": GOVERNED_SAMPLES[0]})
        self.assertEqual(decision["decision"], "block")
        self.assertIn("owning command", decision["reason"])

    def test_codex_hook_allows_non_governed_write(self):
        decision = hooks_logic.pre_tool_use_decision("Write", {"path": "sentinel/cli.py"})
        self.assertEqual(decision["decision"], "allow")


class ClaudePreToolUseHookScript(unittest.TestCase):
    def _run(self, payload):
        return subprocess.run(
            [sys.executable, str(CLAUDE_HOOK)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
        )

    def test_denies_governed_write(self):
        result = self._run({"tool_name": "Write", "tool_input": {"file_path": GOVERNED_SAMPLES[0]}})
        self.assertEqual(result.returncode, 0)
        emitted = json.loads(result.stdout)
        decision = emitted["hookSpecificOutput"]
        self.assertEqual(decision["hookEventName"], "PreToolUse")
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("owning command", decision["permissionDecisionReason"])

    def test_allows_non_governed_write(self):
        result = self._run({"tool_name": "Edit", "tool_input": {"file_path": "sentinel/cli.py"}})
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_denies_gaps_write_naming_the_gap_commands(self):
        # IMP-343: an agent editing gaps.md by hand bypasses the gap gates.
        result = self._run({"tool_name": "Write", "tool_input": {"file_path": f"workspaces/DEMO/{layout.rel('gaps')}"}})
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("/resolve-gaps", decision["permissionDecisionReason"])
        self.assertIn("/gaps", decision["permissionDecisionReason"])

    def test_denies_requirement_register_edit(self):
        result = self._run(
            {"tool_name": "Edit", "tool_input": {"file_path": f"workspaces/DEMO/{layout.rel('requirements')}"}}
        )
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("/ingest", decision["permissionDecisionReason"])

    def test_allows_answer_and_payload_files(self):
        for path in BA_INPUT_SAMPLES:
            result = self._run({"tool_name": "Write", "tool_input": {"file_path": path}})
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "", f"hook must allow BA input: {path}")

    def test_malformed_stdin_fails_closed(self):
        # H29a: a guard that cannot read its input denies with a clear error instead of letting the call through
        result = subprocess.run(
            [sys.executable, str(CLAUDE_HOOK)], input="not json", capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0)
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("guard is unavailable", decision["permissionDecisionReason"])


class GuardFailsClosed(unittest.TestCase):
    """H29a: when the shared logic cannot be imported, every hook surface refuses a write to a workspace file."""

    def _broken_runtime(self, tmp: Path) -> None:
        """A copy of the hooks and the runtime they load, with sentinel.governed_artifacts made unimportable."""
        import shutil

        repo = CLAUDE_HOOK.resolve().parents[2]
        (tmp / ".claude" / "hooks").mkdir(parents=True)
        shutil.copy2(CLAUDE_HOOK, tmp / ".claude" / "hooks" / CLAUDE_HOOK.name)
        (tmp / ".codex" / "hooks").mkdir(parents=True)
        shutil.copy2(repo / ".codex" / "hooks" / "pre_tool_use_policy.py", tmp / ".codex" / "hooks" / "pre_tool_use_policy.py")
        (tmp / "sentinel").mkdir()
        for name in ("__init__.py", "hooks_logic.py"):
            shutil.copy2(repo / "sentinel" / name, tmp / "sentinel" / name)
        (tmp / "sentinel" / "governed_artifacts.py").write_text('raise ImportError("broken on purpose")', encoding="utf-8")

    def test_claude_hook_denies_when_the_logic_is_broken(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._broken_runtime(tmp)
            hook = tmp / ".claude" / "hooks" / CLAUDE_HOOK.name

            def run(payload):
                return subprocess.run([sys.executable, "-I", str(hook)], input=json.dumps(payload), capture_output=True,
                                      text=True, cwd=tmp)

            result = run({"tool_name": "Write", "tool_input": {"file_path": "workspaces/DEMO/notes/x.md"}})
            decision = json.loads(result.stdout)["hookSpecificOutput"]
            self.assertEqual(decision["permissionDecision"], "deny")
            self.assertIn("guard is unavailable", decision["permissionDecisionReason"])
            self.assertIn("broken on purpose", decision["permissionDecisionReason"])
            # reads and files outside workspaces/ are never governed
            self.assertEqual(run({"tool_name": "Read", "tool_input": {"file_path": "workspaces/DEMO/x.md"}}).stdout.strip(), "")
            self.assertEqual(run({"tool_name": "Write", "tool_input": {"file_path": "notes/x.md"}}).stdout.strip(), "")

    def test_codex_hook_blocks_when_the_logic_is_broken(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._broken_runtime(tmp)
            script = (
                "import json, sys; sys.path.insert(0, sys.argv[1]); import pre_tool_use_policy as p; "
                "print(json.dumps([p.pre_tool_use('Write', {'path': 'workspaces/DEMO/x.md'}), "
                "p.pre_tool_use('Write', {'path': 'notes/x.md'})]))"
            )
            result = subprocess.run([sys.executable, "-I", "-c", script, str(tmp / ".codex" / "hooks")],
                                    capture_output=True, text=True, cwd=tmp)
            blocked, allowed = json.loads(result.stdout)
            self.assertEqual(blocked["decision"], "block")
            self.assertIn("broken on purpose", blocked["reason"])
            self.assertEqual(allowed["decision"], "allow")

    def test_hook_loads_only_the_guard_modules(self):
        # the hook runs on every Write/Edit: it loads the stdlib-only guard modules, never the rest of the package
        # (sentinel.core, the layout, the CLI), so it stays fast and a broken runtime elsewhere cannot open it
        script = (
            "import importlib.util, io, json, sys; "
            "sys.stdin = io.StringIO(json.dumps({'tool_name': 'Write', "
            "'tool_input': {'file_path': 'workspaces/_own/projects/DEMO/2_work/gaps.md'}})); "
            "spec = importlib.util.spec_from_file_location('hook', sys.argv[1]); "
            "hook = importlib.util.module_from_spec(spec); spec.loader.exec_module(hook); "
            "out = io.StringIO(); sys.stdout = out; hook.main(); sys.stdout = sys.__stdout__; "
            "print(json.dumps([out.getvalue(), sorted(k for k in sys.modules if k.startswith('sentinel'))]))"
        )
        result = subprocess.run([sys.executable, "-I", "-c", script, str(CLAUDE_HOOK)], capture_output=True, text=True)
        decision, loaded = json.loads(result.stdout)
        self.assertEqual(json.loads(decision)["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(loaded, ["sentinel", "sentinel.governed_artifacts", "sentinel.hooks_logic"])

    def test_vendored_tool_lists_match_the_shared_logic(self):
        import importlib.util

        for path in (CLAUDE_HOOK, CLAUDE_HOOK.resolve().parents[2] / ".codex" / "hooks" / "pre_tool_use_policy.py"):
            spec = importlib.util.spec_from_file_location(f"hook_{path.stem.replace('-', '_')}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(set(module.MUTATING_TOOLS), hooks_logic._MUTATING_TOOLS, path)


class OneGovernedList(unittest.TestCase):
    """IMP-343: the deny hook and /health's hand-edit detection use one list."""

    def test_hook_globs_are_the_hand_edit_globs(self):
        from sentinel.governed_artifacts import LEGACY_GOVERNED_ARTIFACTS
        from sentinel.hooks_logic import LEGACY_WORKSPACE_GLOB_PREFIX, WORKSPACE_GLOB_PREFIX
        from sentinel.protocols import GOVERNED_ARTIFACT_GLOBS as HAND_EDIT_GLOBS

        # H29a: the v2 globs under `workspaces/<client>/projects/<pid>/`, then the 0.5x ones (until /migrate)
        self.assertEqual(
            GOVERNED_ARTIFACT_GLOBS,
            (*(f"{WORKSPACE_GLOB_PREFIX}{glob}" for glob in HAND_EDIT_GLOBS),
             *(f"{LEGACY_WORKSPACE_GLOB_PREFIX}{entry[0]}" for entry in LEGACY_GOVERNED_ARTIFACTS)),
        )

    def test_every_hand_edit_glob_is_denied(self):
        from sentinel.protocols import GOVERNED_ARTIFACT_GLOBS as HAND_EDIT_GLOBS

        for glob in HAND_EDIT_GLOBS:
            concrete = "workspaces/DEMO/" + glob.replace("*", "sample")
            self.assertIsNotNone(governed_artifact_deny_reason("Write", concrete), concrete)

    def test_reason_names_the_owning_command(self):
        expected = {
            f"workspaces/DEMO/{layout.rel('gaps')}": "`/resolve-gaps`",
            f"workspaces/DEMO/{layout.rel('requirements')}": "`/ingest`",
            f"workspaces/DEMO/{layout.rel('brief')}": "`/brief`",
            f"workspaces/DEMO/{layout.rel('prd')}": "`/specs`",
            f"workspaces/DEMO/{layout.rel('backlog_item', name='US-001')}": "`/backlog`",
        }
        for path, command in expected.items():
            reason = governed_artifact_deny_reason("Edit", path)
            self.assertIn(command, reason, path)
            self.assertIn("owning command", reason, path)


class CrossSurfaceConsistency(unittest.TestCase):
    """The three surfaces must protect the same governed set."""

    def test_kilo_deny_lists_every_governed_glob(self):
        # IMP-235: parsed, not a substring match. The substring version passed
        # for seven weeks while the globs sat under a `permissions` key Kilo
        # discards outright — present in the text, absent from the config.
        from sentinel.core.io import parse_json
        from sentinel.doctor import _strip_jsonc

        parsed = parse_json(_strip_jsonc(KILO_CONFIG.read_text(encoding="utf-8-sig")))
        rules = parsed["permission"]["edit"]
        for glob in GOVERNED_ARTIFACT_GLOBS:
            self.assertEqual(
                rules.get(glob),
                "deny",
                f"kilo.jsonc permission.edit does not deny governed glob: {glob}",
            )

    def test_claude_settings_wire_the_pretooluse_deny(self):
        settings = json.loads(CLAUDE_SETTINGS.read_text(encoding="utf-8"))
        pre = settings["hooks"]["PreToolUse"]
        self.assertTrue(pre, "no PreToolUse hook wired")
        entry = pre[0]
        self.assertEqual(entry["matcher"], "Write|Edit")
        commands = " ".join(h.get("command", "") for h in entry["hooks"])
        self.assertIn("deny-governed-artifact-write.py", commands)

    def test_verifier_and_its_example_name_every_governed_glob(self):
        # R34d: the opt-in verifier (tier 3) acts on the same set the deny hook protects, never on old globs only
        for path in (VERIFIER, VERIFIER_EXAMPLE):
            text = path.read_text(encoding="utf-8")
            for glob in GOVERNED_ARTIFACT_GLOBS:
                self.assertIn(glob, text, f"{path.name} does not name governed glob {glob}")

    def test_claude_settings_comment_names_the_v2_globs(self):
        from sentinel.governed_artifacts import WORKSPACE_GLOBS

        comment = json.loads(CLAUDE_SETTINGS.read_text(encoding="utf-8"))["_comment"]
        self.assertIn("workspaces/*/projects/*/", comment)
        for glob in WORKSPACE_GLOBS:
            self.assertIn(glob, comment)
        self.assertNotIn("03_specs", comment)

    def test_every_glob_maps_to_a_denied_concrete_path(self):
        # Ties the glob list (Kilo/settings source of truth) to the regex used by
        # the Codex/Claude hooks — a concretized glob must be denied for a write.
        for glob in GOVERNED_ARTIFACT_GLOBS:
            concrete = glob.replace("workspaces/*/projects/*/", "workspaces/_own/projects/DEMO/").replace(
                "workspaces/*/", "workspaces/DEMO/").replace("/*.md", "/sample.md")
            self.assertIsNotNone(
                governed_artifact_deny_reason("Write", concrete),
                f"glob {glob} concretized to {concrete} is not denied by the shared logic",
            )


if __name__ == "__main__":
    unittest.main()
