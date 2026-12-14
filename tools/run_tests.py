"""Run the unit suite by CI tier (IMP-246), optionally in parallel (IMP-309).

    python tools/run_tests.py --tier fast   # every module except tests/slow_modules.txt
    python tools/run_tests.py --tier full   # the whole suite (same as unittest discover -s tests)
    python tools/run_tests.py --tier full --slowest 10   # ...then the 10 slowest modules
    python tools/run_tests.py --tier fast --jobs safe --slowest 10   # verify.ps1 / verify.sh (0.58.0)
    python tools/run_tests.py --tier full --jobs auto --slowest 10   # ci-full (the full tier runs in CI)

The slow set is an explicit list (``tests/slow_modules.txt``), generated from measured
durations (see below), so the fast tier is reproducible and reviewable.

    python tools/run_tests.py --tier full --jobs auto --refresh-slow   # re-measure, rewrite the slow list (IMP-444; manual)

``tests/slow_modules.txt`` is GENERATED from ``tests/module_timings.json`` (the per-module
seconds of a full parallel run); do not edit it by hand. ``--refresh-slow`` runs the whole
suite and, when it passes, rewrites both files. ``tests/test_run_tests_tool.py`` fails when
the list no longer matches the timings or the timings no longer cover the suite; the
``--refresh-slow`` run itself skips that check (R48), so a refresh works when the timings
are stale, for example with more than 10 unmeasured modules.

Measure on a quiet machine with ``--jobs auto`` (the committed timings come from 16 workers
on 16 CPUs; seconds inflate with load, so a refresh on a smaller or busy machine moves
modules across the threshold). A parallel full run prints a non-failing "refresh suggested"
line when its times disagree with the list. A module that was removed or renamed is skipped
by the fast tier with a one-line note; to drop it from the list, delete its key from
``tests/module_timings.json`` and run ``--slow-from tests/module_timings.json``. The
Windows + LanceDB step of ci-full names ``test_evals_retrieval`` and ``test_core_flow``
by hand: keep it in step if the LanceDB-itself modules change tier.

``--jobs safe`` (0.58.0, what verify uses) sizes the pool by free memory: one worker per
1.5 GB of available RAM, at least 1 and at most 4 (and never more than the CPUs), so a local
run leaves the machine usable. ``--jobs auto`` (one per CPU) stays for an explicit run on a
quiet machine and for CI. The full tier runs in CI (ci-full); locally it is optional, and
``--refresh-slow`` is a manual step on a quiet machine.

``--jobs N`` runs whole modules in N worker processes. Modules are the unit because
a module's fixtures (setUpModule, setUpClass) and its working-directory changes are
process state; inside one worker, modules run one after another exactly as in a
serial run. The slow list goes first, so the longest modules do not start last.
Modules in ``ISOLATED_MODULES`` (subprocess-heavy ones with a timeout, IMP-444) run
last and alone, after the pool is drained, so a timeout measures the module and not the
load of N sibling workers. Each worker's own stdout (the CLI output many tests print) is discarded; failures
come back with their tracebacks.

Stdlib only. Exit code 0 only when every selected test passes.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
SLOW_LIST = TESTS / "slow_modules.txt"
TIMINGS = TESTS / "module_timings.json"
SLOW_SECONDS = 30.0  # a module at or above this, measured under the parallel run (higher than its serial time), goes in the slow list
# Modules that spawn long subprocesses under a timeout (the zipapp /doctor scans the whole
# repo): run alone, never next to N busy workers.
ISOLATED_MODULES = ("test_build_pyz",)


def slow_module_order() -> list[str]:
    """The slow list in its file order (slowest first)."""
    if not SLOW_LIST.is_file():
        return []
    names: list[str] = []
    for line in SLOW_LIST.read_text(encoding="utf-8").splitlines():
        name = line.split("#", 1)[0].strip()
        if name and name not in names:
            names.append(name)
    return names


def slow_modules() -> set[str]:
    return set(slow_module_order())


def selected_modules(tier: str) -> list[str]:
    modules = sorted(path.stem for path in TESTS.glob("test_*.py"))
    if tier == "full":
        return modules
    slow = slow_modules()
    unknown = sorted(slow - set(modules))
    if unknown:  # a removed/renamed module must not stop the run (staleness_problems tolerates a few)
        print(f"note: tests/slow_modules.txt names modules that no longer exist, skipped: {', '.join(unknown)}", file=sys.stderr)
    return [name for name in modules if name not in slow]


def schedule(modules: list[str], slow_first: list[str]) -> list[str]:
    """Longest first: the slow list in its order, then the rest alphabetically."""
    chosen = set(modules)
    head = [name for name in slow_first if name in chosen]
    return head + [name for name in modules if name not in set(head)]


class TimedResult(unittest.TextTestResult):
    """Attributes the time between two finished tests (fixtures included) to the later test's module."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.module_seconds: dict[str, float] = {}
        self.module_tests: dict[str, int] = {}
        self._mark = time.perf_counter()

    def stopTest(self, test):
        super().stopTest(test)
        now = time.perf_counter()
        module = type(test).__module__
        self.module_seconds[module] = self.module_seconds.get(module, 0.0) + (now - self._mark)
        self.module_tests[module] = self.module_tests.get(module, 0) + 1
        self._mark = now


def slowest_report(result, top: int) -> str:
    """IMP-305: where the suite's time goes, so a jump shows in the PR that causes it.

    `result` is anything with `module_seconds` and `module_tests` mappings.
    """
    total = sum(result.module_seconds.values()) or 1.0
    slowest = sorted(result.module_seconds.items(), key=lambda item: -item[1])[:top]
    lines = [f"Slowest {len(slowest)} test modules (of {len(result.module_seconds)}):"]
    for module, seconds in slowest:
        lines.append(f"  {seconds:7.1f}s  {100 * seconds / total:4.1f}%  {result.module_tests[module]:4d} tests  {module}")
    return "\n".join(lines)


# --- measured timings -> slow list (IMP-444) --------------------------------------


def timings_payload(result) -> dict:
    """Per-module seconds and test count of a run, in a stable order (slowest first)."""
    rows = {m: {"seconds": round(result.module_seconds[m], 1), "tests": result.module_tests.get(m, 0)}
            for m in result.module_seconds}
    return dict(sorted(rows.items(), key=lambda item: (-item[1]["seconds"], item[0])))


def load_timings(path: Path = TIMINGS) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def render_slow_list(timings: dict, threshold: float = SLOW_SECONDS) -> str:
    """The text of tests/slow_modules.txt for these timings: slowest first, one module a line."""
    slow = sorted(((row["seconds"], name) for name, row in timings.items() if row["seconds"] >= threshold),
                  key=lambda item: (-item[0], item[1]))
    lines = [
        "# GENERATED by `python tools/run_tests.py --tier full --jobs auto --refresh-slow` (IMP-444).",
        f"# Modules that took {threshold:g} s or more in the last measured full parallel run (tests/module_timings.json),",
        "# slowest first. They leave the fast tier and are scheduled first in a parallel run. Do not edit by hand.",
        "",
    ]
    lines += [f"{name}  # {seconds:.0f} s" for seconds, name in slow]
    return "\n".join(lines) + "\n"


def staleness_problems(timings: dict, modules: list[str], tolerance: int = 10) -> list[str]:
    """Why the committed timings no longer describe the suite; empty while within tolerance.

    Counts, not seconds: durations vary from run to run, which would make a check flap;
    the membership of the suite does not.
    """
    problems: list[str] = []
    unmeasured = sorted(set(modules) - set(timings))
    gone = sorted(set(timings) - set(modules))
    if len(unmeasured) > tolerance:
        problems.append(f"{len(unmeasured)} modules have no timing (tolerance {tolerance}): {', '.join(unmeasured[:5])}...")
    if len(gone) > tolerance:
        problems.append(f"{len(gone)} timed modules no longer exist (tolerance {tolerance}): {', '.join(gone[:5])}...")
    if SLOW_LIST.is_file() and SLOW_LIST.read_text(encoding="utf-8") != render_slow_list(timings):
        problems.append("tests/slow_modules.txt does not match tests/module_timings.json")
    return problems


def refresh_suggestions(module_seconds: dict, listed: set, threshold: float = SLOW_SECONDS) -> list[str]:
    """Advice, never a failure: modules whose measured time disagrees with the slow list.

    A module at or above the threshold that is not listed, or a listed one that took less
    than half of it. Pure function of the numbers, so it is tested without timing anything.
    """
    unlisted = sorted((name for name, sec in module_seconds.items() if sec >= threshold and name not in listed),
                      key=lambda name: -module_seconds[name])
    shrunk = sorted(name for name in listed if name in module_seconds and module_seconds[name] < threshold / 2)
    lines = [f"  {name}: {module_seconds[name]:.0f} s, not in the slow list" for name in unlisted]
    lines += [f"  {name}: {module_seconds[name]:.0f} s, listed as slow" for name in shrunk]
    if not lines:
        return []
    return [f"slow list out of date ({len(lines)} modules); refresh on a quiet machine with "
            "`python tools/run_tests.py --tier full --jobs auto --refresh-slow`"] + lines


# --- parallel run (IMP-309) -------------------------------------------------------


def _worker_init() -> None:
    sys.path.insert(0, str(TESTS))
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 - lives as long as the worker


def run_module(name: str) -> dict:
    """Run one test module in this process; return a picklable summary."""
    stream = io.StringIO()
    start = time.perf_counter()
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName(name)
    except Exception as exc:  # an import error is a failure of the module, not of the run
        return {"module": name, "run": 0, "seconds": 0.0, "skipped": 0, "tests": {},
                "problems": [("ERROR", name, f"{type(exc).__name__}: {exc}")]}
    runner = unittest.TextTestRunner(stream=stream, verbosity=0, resultclass=TimedResult)
    result = runner.run(suite)
    problems = [("FAIL", test.id(), trace) for test, trace in result.failures]
    problems += [("ERROR", getattr(test, "id", lambda: str(test))(), trace) for test, trace in result.errors]
    problems += [("FAIL", test.id(), "unexpected success") for test in result.unexpectedSuccesses]
    return {
        "module": name,
        "run": result.testsRun,
        "seconds": time.perf_counter() - start,
        "skipped": len(result.skipped),
        "module_seconds": result.module_seconds,
        "module_tests": result.module_tests,
        "problems": problems,
    }


class MergedResult:
    """The per-module summaries of a parallel run, added up."""

    def __init__(self, summaries: list[dict]):
        self.summaries = summaries
        self.run = sum(item["run"] for item in summaries)
        self.skipped = sum(item["skipped"] for item in summaries)
        self.problems = [problem for item in summaries for problem in item["problems"]]
        self.module_seconds: dict[str, float] = {}
        self.module_tests: dict[str, int] = {}
        for item in summaries:
            for module, seconds in (item.get("module_seconds") or {item["module"]: item["seconds"]}).items():
                self.module_seconds[module] = self.module_seconds.get(module, 0.0) + seconds
            for module, count in (item.get("module_tests") or {item["module"]: item["run"]}).items():
                self.module_tests[module] = self.module_tests.get(module, 0) + count

    def was_successful(self) -> bool:
        return not self.problems

    def report(self, elapsed: float) -> str:
        """The same closing lines as unittest's runner, so tooling that reads them keeps working."""
        separator = "=" * 70
        lines: list[str] = []
        for kind, test_id, trace in self.problems:
            lines += [separator, f"{kind}: {test_id}", "-" * 70, trace.rstrip()]
        lines += ["-" * 70, f"Ran {self.run} tests in {elapsed:.3f}s", ""]
        failures = sum(1 for kind, _, _ in self.problems if kind == "FAIL")
        errors = len(self.problems) - failures
        extras = [f"failures={failures}"] * bool(failures) + [f"errors={errors}"] * bool(errors)
        extras += [f"skipped={self.skipped}"] * bool(self.skipped)
        status = "FAILED" if self.problems else "OK"
        lines.append(f"{status} ({', '.join(extras)})" if extras else status)
        return "\n".join(lines)


SAFE_GB_PER_WORKER = 1.5  # a worker running the heaviest modules peaks around this
SAFE_MAX_WORKERS = 4


def available_memory_bytes() -> int | None:
    """Free RAM the OS reports as available now (stdlib only); None when it cannot be read."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _Status(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            status = _Status()
            status.dwLength = ctypes.sizeof(_Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys)
            return None
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        return int(os.sysconf("SC_AVPHYS_PAGES")) * int(os.sysconf("SC_PAGE_SIZE"))
    except (OSError, ValueError, AttributeError):
        return None


def safe_jobs(free_bytes: int | None, cpus: int | None = None) -> int:
    """``--jobs safe``: one worker per 1.5 GB of free RAM, from 1 to 4, never more than the CPUs.
    Unknown free memory means 1 worker."""
    if not free_bytes or free_bytes <= 0:
        return 1
    by_memory = int(free_bytes / (SAFE_GB_PER_WORKER * 1024 ** 3))
    return max(1, min(by_memory, SAFE_MAX_WORKERS, max(1, cpus or os.cpu_count() or 1)))


def resolve_jobs(value: str) -> int:
    if value == "auto":
        return max(1, os.cpu_count() or 1)
    if value == "safe":
        return safe_jobs(available_memory_bytes())
    jobs = int(value)
    if jobs < 1:
        raise SystemExit("--jobs must be a positive number, 'safe' or 'auto'")
    return jobs


def run_parallel(modules: list[str], jobs: int) -> MergedResult:
    import multiprocessing

    isolated = [name for name in ISOLATED_MODULES if name in modules]
    ordered = schedule([name for name in modules if name not in isolated], slow_module_order())
    context = multiprocessing.get_context("spawn")
    with context.Pool(processes=jobs, initializer=_worker_init) as pool:
        summaries = list(pool.imap_unordered(run_module, ordered, chunksize=1))
    if isolated:  # alone: the pool above is closed, nothing else is running
        with context.Pool(processes=1, initializer=_worker_init) as pool:
            summaries += pool.map(run_module, isolated, chunksize=1)
    return MergedResult(summaries)


def refresh_env(args: argparse.Namespace) -> dict[str, str]:
    """Environment for the run: ``--refresh-slow`` tells the committed-timings test to stand down."""
    return {"SENTINEL_REFRESHING_SLOW": "1"} if getattr(args, "refresh_slow", False) else {}


def main(argv: list[str] | None = None) -> int:
    # A failure message with a non-ASCII character (an arrow, an accent) used to crash the
    # final report on a Windows cp1252 console and hide which test failed.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tier", choices=("fast", "full"), default="fast")
    parser.add_argument("--slowest", type=int, default=0, metavar="N", help="list the N slowest test modules at the end")
    parser.add_argument("--jobs", default="1", metavar="N", help="worker processes; 'safe' sizes them by free RAM (1 per 1.5 GB, 1 to 4: what verify uses), "
                             "'auto' one per CPU (default 1)")
    parser.add_argument("--timings-out", default="", metavar="FILE",
                        help="write the per-module timings of this parallel run to FILE, even when a test failed")
    parser.add_argument("--slow-from", default="", metavar="FILE",
                        help="do not run anything: write tests/module_timings.json and tests/slow_modules.txt from a --timings-out file")
    parser.add_argument("--refresh-slow", action="store_true",
                        help="after a passing full parallel run, rewrite tests/module_timings.json and tests/slow_modules.txt")
    args = parser.parse_args(argv)
    if args.slow_from:
        timings = json.loads(Path(args.slow_from).read_text(encoding="utf-8"))
        TIMINGS.write_text(json.dumps(timings, indent=1) + "\n", encoding="utf-8")
        SLOW_LIST.write_text(render_slow_list(timings), encoding="utf-8")
        print(f"wrote {TIMINGS.name} ({len(timings)} modules) and {SLOW_LIST.name}", flush=True)
        return 0
    if args.refresh_slow and (args.tier != "full" or resolve_jobs(args.jobs) == 1):
        raise SystemExit("--refresh-slow needs --tier full and --jobs > 1 (timings are measured under the parallel run)")
    sys.path.insert(0, str(TESTS))
    sys.path.insert(0, str(ROOT))
    modules = selected_modules(args.tier)
    jobs = resolve_jobs(args.jobs)
    print(f"tier={args.tier}: {len(modules)} modules, jobs={jobs}", flush=True)
    if jobs == 1:
        suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
        result = unittest.TextTestRunner(verbosity=1, resultclass=TimedResult).run(suite)
        if args.slowest:
            print("\n" + slowest_report(result, args.slowest), flush=True)
        return 0 if result.wasSuccessful() else 1
    os.environ.update(refresh_env(args))  # before the pool: spawned workers inherit os.environ
    start = time.perf_counter()
    merged = run_parallel(modules, jobs)
    print(merged.report(time.perf_counter() - start), flush=True)
    if args.slowest:
        print("\n" + slowest_report(merged, args.slowest), flush=True)
    if args.tier == "full" and not args.refresh_slow:
        for line in refresh_suggestions(merged.module_seconds, slow_modules()):
            print(line, flush=True)
    if args.timings_out:
        Path(args.timings_out).write_text(json.dumps(timings_payload(merged), indent=1) + "\n", encoding="utf-8")
    if args.refresh_slow:
        if not merged.was_successful():
            print("slow list NOT refreshed: the run failed", flush=True)
        else:
            timings = timings_payload(merged)
            TIMINGS.write_text(json.dumps(timings, indent=1) + "\n", encoding="utf-8")
            SLOW_LIST.write_text(render_slow_list(timings), encoding="utf-8")
            print(f"refreshed {TIMINGS.name} ({len(timings)} modules) and {SLOW_LIST.name}", flush=True)
    return 0 if merged.was_successful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
