"""Include self-contained G4/G3 diagnostics in offline discovery."""
from pathlib import Path
import sys
import unittest


def load_tests(loader, tests, pattern):
    root = Path(__file__).resolve().parent
    for number in list(range(142, 223)) + [230, 240, 250, 260, 270, 280, 290, 300, 310, 320, 330, 340, 350, 351, 360, 370, 380, 390, 400, 410, 420, 430]:
        folder = root / ("s%d" % number)
        paths = sys.path[:]
        try:
            suite = unittest.TestLoader().discover(str(folder), "test*.py")
            tests.addTests(suite)
        finally:
            sys.path[:] = paths
    return tests
