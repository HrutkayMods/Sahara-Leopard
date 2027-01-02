"""Synthetic cases. Run python3 -m unittest test_usage1800 from diagnostics."""
import unittest
import usage1800 as m

ROOT = "root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
USAGE = tuple("example %d" % i for i in range(12))
LINES = m.LOADS + (m.REJECT,) + USAGE
CALLS = tuple((0x22304 + i * 16, 0x260f4) for i in range(12))


class UsageProbe(unittest.TestCase):
    def check(self, lines=LINES, status=1, before=ROOT, after=ROOT, usage=USAGE):
        return m.review(lines, usage, status, before, after)

    def test_result(self):
        self.assertEqual(self.check(), ())

    def test_library_order(self):
        self.assertEqual(self.check(LINES[:4][::-1] + LINES[4:]), ())

    def test_duplicate_image(self):
        self.assertIn("images", self.check((LINES[1],) + LINES[1:]))

    def test_stock_path(self):
        self.assertIn("images", self.check((m.PREFIX + "/sbin/fsck_hfs",) + LINES[1:]))

    def test_wrong_option(self):
        self.assertIn("rejection", self.check(m.LOADS + ("illegal option -- X",) + USAGE))

    def test_missing_last(self):
        self.assertIn("usage", self.check(LINES[:-1]))

    def test_wrong_order(self):
        self.assertIn("usage", self.check(LINES[:5] + USAGE[::-1]))

    def test_extra_output(self):
        self.assertIn("usage", self.check(LINES + ("other",)))

    def test_short_reference(self):
        self.assertIn("usage", self.check(LINES[:-1], usage=USAGE[:-1]))

    def test_zero(self):
        self.assertIn("status", self.check(status=0))

    def test_bool(self):
        self.assertIn("status", self.check(status=True))

    def test_changed_mounts(self):
        self.assertIn("mounts", self.check(after=ROOT.replace("journaled", "other")))

    def test_writable(self):
        rw = ROOT.replace("read-only", "rw")
        self.assertIn("mounts", self.check(before=rw, after=rw))

    def test_graph(self):
        self.assertTrue(m.usage_calls(CALLS, 1))

    def test_missing_site(self):
        self.assertFalse(m.usage_calls(CALLS[:-1], 1))

    def test_original_logger(self):
        self.assertFalse(m.usage_calls(((0x22304, 0x2460c),) + CALLS[1:], 1))

    def test_exit_argument(self):
        self.assertFalse(m.usage_calls(CALLS, 8))

    def test_exhausted(self):
        self.assertEqual(m.deferred_open(30), (60, 60, False))

    def test_first(self):
        self.assertEqual(m.deferred_open(30, 1), (1, 0, True))

    def test_last(self):
        self.assertEqual(m.deferred_open(30, 60), (60, 59, True))

    def test_too_late(self):
        self.assertEqual(m.deferred_open(30, 61), (60, 60, False))

    def test_missing_path(self):
        self.assertEqual(m.deferred_open(2), (1, 0, False))

    def test_permission(self):
        self.assertEqual(m.deferred_open(13, 2), (1, 0, False))

    def test_negative(self):
        self.assertRaises(ValueError, m.deferred_open, 30, -1)

    def test_no_errno(self):
        self.assertRaises(ValueError, m.deferred_open, 0)
