"""Run from diagnostics with python3 -m unittest test_option1700."""
import unittest
import option1700 as m

RO = "root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
LOADS = tuple(m.PREFIX + p for p in m.LOADED)
CASE = LOADS + m.DIAGNOSTICS
CALLS = tuple((pc, 0x2460c) for pc in range(0x22304, 0x223c4, 16))


class OptionProbe(unittest.TestCase):
    def test_photo(self):
        self.assertEqual(m.review(CASE, 8, RO, RO), ())

    def test_order(self):
        self.assertEqual(m.review(LOADS[::-1] + m.DIAGNOSTICS, 8, RO, RO), ())

    def test_wrong_main(self):
        self.assertIn("images", m.review(("dyld: loaded: /sbin/fsck",) + CASE[1:], 8, RO, RO))

    def test_duplicate(self):
        self.assertIn("images", m.review(CASE + LOADS[:1], 8, RO, RO))

    def test_missing(self):
        self.assertIn("images", m.review(CASE[1:], 8, RO, RO))

    def test_unexpected_status(self):
        self.assertIn("status", m.review(CASE, 0, RO, RO))

    def test_rejection_required(self):
        self.assertIn("diagnostics", m.review(LOADS, 8, RO, RO))

    def test_extra_error(self):
        self.assertIn("diagnostics", m.review(CASE + ("dyld: failed",), 8, RO, RO))

    def test_root_changed(self):
        self.assertIn("mounts", m.review(CASE, 8, RO, RO.replace("read-only", "rw")))

    def test_root_writable(self):
        rw = RO.replace("read-only", "rw")
        self.assertIn("mounts", m.review(CASE, 8, rw, rw))

    def test_empty(self):
        self.assertEqual(m.helper_vector("", "DEVICE")[1], ("fsck_hfs", "DEVICE", None))

    def test_dash(self):
        self.assertEqual(m.helper_vector("-", "DEVICE"), m.helper_vector("", "DEVICE"))

    def test_flags(self):
        self.assertEqual(m.helper_vector("-p", "DEVICE"),
                         ("/sbin/fsck_hfs", ("fsck_hfs", "-p", "DEVICE", None)))

    def test_two_flags(self):
        self.assertEqual(m.helper_vector("-fy", "DEVICE")[1][1], "-fy")

    def test_invalid(self):
        self.assertRaises(ValueError, m.helper_vector, "-Z", "DEVICE")

    def test_length(self):
        self.assertRaises(ValueError, m.helper_vector, "-ppppppp", "DEVICE")

    def test_missing_label(self):
        self.assertRaises(ValueError, m.helper_vector, "-p", "")

    def test_wait_codes(self):
        for code in range(256):
            self.assertEqual(m.intermediate_status(code << 8), code)

    def test_low_bits(self):
        self.assertEqual(m.intermediate_status(0x804), 0)

    def test_invalid_status(self):
        self.assertRaises(ValueError, m.intermediate_status, -1)

    def test_overflow(self):
        self.assertRaises(ValueError, m.intermediate_status, 65536)

    def test_deferred(self):
        self.assertTrue(m.matches_deferred_case(CALLS, 1))

    def test_missing_call(self):
        self.assertFalse(m.matches_deferred_case(CALLS[:-1], 1))

    def test_changed_call(self):
        self.assertFalse(m.matches_deferred_case(CALLS[:-1] + ((0x223b4, 0),), 1))

    def test_wrong_exit(self):
        self.assertFalse(m.matches_deferred_case(CALLS, 8))
