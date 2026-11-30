"""IMP-305: tools/run_tests.py lists where the suite's time goes."""
from __future__ import annotations

import importlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tool():
    # Imported by its real name: worker processes (spawn) re-import the module that
    # defines the functions they run, so it must be importable from sys.path.
    # IMP-444: the runner loads tests by bare name (tests/ on sys.path). Run as
    # `python -m unittest tests.test_run_tests_tool` from the root, tests/ is not on the
    # path, so the serial loader here failed to import them while the workers (which add
    # tests/) did not: 2 != 6. Put tests/ on the path the way the runner does.
    for entry in (ROOT / "tools", ROOT / "tests"):
        if str(entry) not in sys.path:
            sys.path.insert(0, str(entry))
    return importlib.import_module("run_tests")


class _Fast(unittest.TestCase):
    def test_one(self) -> None:
        pass

    def test_two(self) -> None:
        pass


class SlowestReportTests(unittest.TestCase):
    def test_the_report_names_each_module_with_its_tests(self) -> None:
        tool = _tool()
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(_Fast)
        result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=tool.TimedResult).run(suite)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(result.module_tests, {__name__: 2})
        report = tool.slowest_report(result, 10)
        self.assertIn("Slowest 1 test modules (of 1):", report)
        self.assertIn(f"2 tests  {__name__}", report)

    def test_slow_modules_list_names_existing_modules(self) -> None:
        tool = _tool()
        self.assertTrue(tool.selected_modules("fast"))  # raises if the slow list names a missing module


class ParallelRunTests(unittest.TestCase):
    """IMP-309: --jobs runs whole modules in worker processes and adds the results up."""

    def test_the_slow_list_goes_first_in_its_order(self) -> None:
        tool = _tool()
        order = tool.schedule(["test_a", "test_b", "test_c", "test_slow1", "test_slow2"], ["test_slow2", "test_slow1", "test_gone"])
        self.assertEqual(order, ["test_slow2", "test_slow1", "test_a", "test_b", "test_c"])

    def test_the_merged_report_keeps_unittest_closing_lines(self) -> None:
        tool = _tool()
        ok = tool.MergedResult([
            {"module": "test_a", "run": 3, "seconds": 1.0, "skipped": 1, "problems": []},
            {"module": "test_b", "run": 2, "seconds": 2.0, "skipped": 0, "problems": []},
        ])
        self.assertTrue(ok.was_successful())
        self.assertTrue(ok.report(3.5).endswith("Ran 5 tests in 3.500s\n\nOK (skipped=1)"))
        self.assertEqual(ok.module_tests, {"test_a": 3, "test_b": 2})
        failed = tool.MergedResult([
            {"module": "test_a", "run": 2, "seconds": 1.0, "skipped": 0,
             "problems": [("FAIL", "test_a.T.test_x", "Traceback\nAssertionError: boom"), ("ERROR", "test_a.T.test_y", "Traceback")]},
        ])
        report = failed.report(1.0)
        self.assertFalse(failed.was_successful())
        self.assertIn("FAIL: test_a.T.test_x", report)
        self.assertIn("AssertionError: boom", report)
        self.assertTrue(report.endswith("FAILED (failures=1, errors=1)"))

    def test_jobs_auto_is_one_per_cpu_and_zero_is_refused(self) -> None:
        tool = _tool()
        self.assertGreaterEqual(tool.resolve_jobs("auto"), 1)
        self.assertEqual(tool.resolve_jobs("3"), 3)
        with self.assertRaises(SystemExit):
            tool.resolve_jobs("0")

    def test_a_real_parallel_run_counts_every_test(self) -> None:
        import multiprocessing

        if multiprocessing.current_process().daemon:
            self.skipTest("already inside a --jobs worker, which cannot start processes of its own")
        tool = _tool()
        modules = ["test_prioritization_reference", "test_intake_triage_skill"]
        serial = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromNames(modules))
        merged = tool.run_parallel(modules, 2)
        self.assertFalse(serial.errors, "the serial side must load the same modules the workers do")
        self.assertTrue(merged.was_successful(), merged.problems)
        self.assertEqual(merged.run, serial.testsRun)
        self.assertEqual(set(merged.module_tests), set(modules))


class MeasuredSlowListTests(unittest.TestCase):
    """IMP-444: slow_modules.txt comes from measured timings, and a stale list fails here."""

    def test_the_slow_list_is_what_the_timings_say_slowest_first(self) -> None:
        tool = _tool()
        timings = {"test_a": {"seconds": 3.0, "tests": 4}, "test_b": {"seconds": 40.2, "tests": 9},
                   "test_c": {"seconds": tool.SLOW_SECONDS, "tests": 1}, "test_d": {"seconds": 40.2, "tests": 2}}
        text = tool.render_slow_list(timings)
        names = [line.split("#", 1)[0].strip() for line in text.splitlines() if line and not line.startswith("#")]
        self.assertEqual(names, ["test_b", "test_d", "test_c"])  # ties by name; test_a is under the threshold
        self.assertEqual(tool.render_slow_list(timings), text)  # deterministic: refreshing twice changes nothing

    def test_the_committed_list_and_timings_describe_the_current_suite(self) -> None:
        tool = _tool()
        modules = sorted(path.stem for path in (ROOT / "tests").glob("test_*.py"))
        self.assertEqual(tool.staleness_problems(tool.load_timings(), modules), [],
                         "run: python tools/run_tests.py --tier full --jobs auto --refresh-slow")

    def test_staleness_tolerates_a_few_new_modules_but_not_a_pile(self) -> None:
        tool = _tool()
        timings = {f"test_m{i}": {"seconds": 1.0, "tests": 1} for i in range(30)}
        modules = list(timings)
        original = tool.SLOW_LIST
        try:
            tool.SLOW_LIST = ROOT / "tests" / "no_such_list.txt"  # only the membership is under test here
            self.assertEqual(tool.staleness_problems(timings, modules + ["test_new1", "test_new2"]), [])
            many = modules + [f"test_new{i}" for i in range(11)]
            self.assertTrue(any("no timing" in item for item in tool.staleness_problems(timings, many)))
            self.assertTrue(any("no longer exist" in item for item in tool.staleness_problems(timings, modules[:15])))
        finally:
            tool.SLOW_LIST = original

    def test_the_isolated_modules_exist(self) -> None:
        tool = _tool()
        for name in tool.ISOLATED_MODULES:
            self.assertTrue((ROOT / "tests" / f"{name}.py").is_file(), name)


if __name__ == "__main__":
    unittest.main()
