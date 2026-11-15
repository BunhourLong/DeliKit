"""Score one candidate directory against a held-out suite.

usage: score.py <heldout_test.py> <candidate-dir>
Prints "<passed>/<total>" and the names of the failed tests. The candidate's own
directory is the only project code on the import path.
"""
import subprocess
import sys

DRIVER = r"""
import importlib.util, sys, unittest
spec = importlib.util.spec_from_file_location("heldout_test", sys.argv[1])
module = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(module)
except BaseException as error:  # the candidate does not even import
    print("0/? import failed: %r" % (error,))
    sys.exit(0)
suite = unittest.defaultTestLoader.loadTestsFromModule(module)
result = unittest.TestResult()
suite.run(result)
# a failed subTest counts once, against the test method that holds it
failed = sorted({getattr(test, "test_case", test).id().rsplit(".", 1)[-1]
                 for test, _ in result.failures + result.errors})
print("%d/%d %s" % (result.testsRun - len(failed), result.testsRun, " ".join(failed)))
"""


def score(evaluator, candidate):
    try:
        done = subprocess.run([sys.executable, "-c", DRIVER, evaluator], cwd=candidate,
                              capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return "0/? timed out"
    return (done.stdout.strip().splitlines() or ["0/? no output: " + done.stderr.strip()[-200:]])[-1]


if __name__ == "__main__":
    print(score(sys.argv[1], sys.argv[2]))
