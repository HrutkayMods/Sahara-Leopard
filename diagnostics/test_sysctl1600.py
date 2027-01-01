"""Synthetic fixtures. Run with python3 -m unittest test_sysctl1600."""
import unittest
import sysctl1600 as m

ROOT = "root_device on / (hfs, local, read-only, journaled)"
DEV = "devfs on /dev (devfs, local)"
RO = ROOT + "\n" + DEV
LOAD = [m.PREFIX + path for path in m.IMAGES]
OK = LOAD + ["18", "9"]
STOCK = bytes.fromhex("feedface 00000012 0000000a 00000002") + bytes(16)
REF = STOCK[:8] + bytes(4) + STOCK[12:]


class Query(unittest.TestCase):
    def check(self, lines=OK, status=0, before=RO, after=RO):
        return m.review("\n".join(lines), status, before, after)

    def test_match(self):
        self.assertEqual(self.check(), ())

    def test_load_order(self):
        self.assertEqual(self.check(LOAD[::-1] + OK[-2:]), ())

    def test_missing_main(self):
        self.assertEqual(self.check(OK[1:]), ("images",))

    def test_missing_math(self):
        self.assertEqual(self.check(OK[:3] + OK[4:]), ("images",))

    def test_duplicate(self):
        self.assertEqual(self.check(OK + LOAD[:1]), ("images",))

    def test_stock_system(self):
        other = [s.replace(m.LIBRARY_DIR + "libSystem", "/usr/lib/libSystem") for s in OK]
        self.assertEqual(self.check(other), ("images",))

    def test_extra(self):
        self.assertEqual(self.check(OK + [m.PREFIX + "/other"]), ("images",))

    def test_wrong_order(self):
        self.assertEqual(self.check(LOAD + ["9", "18"]), ("values",))

    def test_subtype(self):
        self.assertEqual(self.check(OK[:-1] + ["10"]), ("values",))

    def test_diagnostic(self):
        self.assertEqual(self.check(OK + ["warning"]), ("values",))

    def test_missing_value(self):
        self.assertEqual(self.check(OK[:-1]), ("values",))

    def test_exit(self):
        self.assertEqual(self.check(status=1), ("status",))

    def test_unknown_status(self):
        self.assertEqual(self.check(status=None), ("status",))

    def test_changed(self):
        self.assertEqual(self.check(after=DEV + "\n" + ROOT), ("mounts",))

    def test_rw(self):
        self.assertFalse(m.readonly(RO.replace("read-only", "rw")))

    def test_conflicting_flags(self):
        self.assertFalse(m.readonly(RO.replace("journaled", "read-write")))

    def test_extra_volume(self):
        self.assertFalse(m.readonly(RO + "\nextra"))

    def test_no_dev(self):
        self.assertFalse(m.readonly(ROOT))

    def test_partition(self):
        self.assertTrue(m.readonly(RO.replace("root_device", "/dev/disk1s3")))

    def test_g3_row(self):
        self.assertEqual(m.excluded([("a", 9), ("b", 0), ("c", 10)]), ["c"])

    def test_two_candidates(self):
        self.assertEqual(m.excluded([("tool", 10), ("lib", 10)]), ["tool", "lib"])

    def test_control(self):
        self.assertTrue(m.subtype_only(STOCK, REF))

    def test_code_difference(self):
        self.assertFalse(m.subtype_only(STOCK, REF[:-1] + b"x"))

    def test_truncated(self):
        self.assertFalse(m.subtype_only(STOCK[:16], REF[:16]))

    def test_wrong_kind(self):
        self.assertFalse(m.subtype_only(REF, STOCK))
