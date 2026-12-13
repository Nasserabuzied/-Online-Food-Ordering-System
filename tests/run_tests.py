"""Runs every test and writes the test-case table (ID, requirement, steps, input, expected, actual, verdict)."""
import csv
import datetime
import sys
import unittest

sys.path.insert(0, ".")


class Recorder(unittest.TextTestResult):
    rows = []

    def _row(self, test, verdict, detail=""):
        meta = getattr(getattr(test, test._testMethodName), "meta", None)
        if not meta:
            return
        actual = test.actual if verdict == "Pass" and test.actual else (detail or test.actual)
        self.rows.append({**meta, "actual": actual, "verdict": verdict})

    def addSuccess(self, test):
        super().addSuccess(test)
        self._row(test, "Pass")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._row(test, "Fail", str(err[1]).splitlines()[0][:200])

    def addError(self, test, err):
        super().addError(test, err)
        self._row(test, "Fail", "Error: " + str(err[1]).splitlines()[0][:200])


def main():
    suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
    runner = unittest.TextTestRunner(resultclass=Recorder, verbosity=0)
    result = runner.run(suite)
    rows = sorted(Recorder.rows, key=lambda r: r["id"])
    fields = ["id", "req", "steps", "input", "expected", "actual", "verdict"]
    with open("docs/test_results.csv", "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    passed = sum(r["verdict"] == "Pass" for r in rows)
    print(f"\n{passed}/{len(rows)} test cases passed ({datetime.date.today()})")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
