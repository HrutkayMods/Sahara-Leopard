"""Offline checks for 0.29 relative to the verified 0.28 copy."""
from pathlib import Path
import unittest

import baseline
import plan_26
import plan_27
import plan_28
import plan_29
import prepare_reply
import prepare_roundtrip


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.words = {a: new for a, old, new in plan_29.EDITS}

    def target(self, pc, conditional=False):
        word = self.words[pc]
        self.assertEqual(word >> 26, 16 if conditional else 18)
        self.assertEqual(word & 3, 0)
        sign = 1 << (15 if conditional else 25)
        return pc + (word & (sign - 4)) - (word & sign)

    def test_source(self):
        self.assertEqual(prepare_roundtrip.STAGE, 'Sahara28')
        self.assertEqual(prepare_roundtrip.FILES[0][1],
                         '427c3f282ecdd3eb6378655edda76dbc960cde71770e492821a60d1ca8b0f383')
        self.assertEqual(len(self.words), len(plan_29.EDITS))
        previous = {a: new for a, old, new in plan_26.EDITS + plan_27.EDITS + plan_28.EDITS}
        for a, old, new in plan_29.EDITS:
            self.assertEqual(a % 4, 0)
            self.assertNotEqual(old, new)
            if a in previous:
                self.assertEqual(previous[a], old)

    def test_isolation(self):
        self.assertEqual(prepare_reply.SAFE_IMPORTS, prepare_roundtrip.SAFE_IMPORTS)
        self.assertTrue(set(self.words).isdisjoint(baseline.TRAPS))
        for pc in (0x2090, 0x6f10, 0x665c, 0x93c4, 0x93f0, 0xa304,
                   0xa188, 0xa1d0, 0xa174, 0xa180, 0xa1b8, 0xa1c4, 0x7ad4):
            self.assertNotIn(pc, self.words)

    def test_resend_after_validation(self):
        self.assertEqual(self.target(0xa344), 0xa364)
        self.assertEqual(self.words[0xa364], 0x38000013)
        self.assertEqual(self.words[0xa368], 0x901c0000)
        self.assertEqual(self.words[0xa36c], 0x923c0008)
        self.assertEqual(self.words[0xa370], 0x38a00024)
        self.assertEqual(self.target(0xa374), 0xa170)
        self.assertEqual(self.target(0xa190, True), 0xa3b4)
        self.assertEqual(self.target(0xa3b8, True), 0xa1ac)
        self.assertEqual(self.words[0xa3bc], 0)

    def test_receive_fields(self):
        for addr, offset, compare, stop in (
                (0xa228, 4, 0x28000024, 0xa260), (0xa234, 12, 0x7c008800, 0xa264),
                (0xa110, 20, 0x2800538a, 0xa268), (0xa378, 32, 0x2c00fed1, 0xa26c),
                (0xa2e4, 8, 0x2c000000, 0xa19c), (0xa2a0, 0, 0x2c000000, 0xa1a0)):
            self.assertEqual(self.words[addr], 0x801e0000 | offset)
            self.assertEqual(self.words[addr+4], compare)
            self.assertEqual(self.target(addr+8, True), stop)
            self.assertEqual(self.words[stop], 0)

    def test_receive_phases(self):
        self.assertEqual(self.words[0xa3a8], 0x3a000000)
        self.assertEqual(self.words[0xa194], 0x60000000)
        self.assertEqual(self.target(0xa274, True), 0xa220)
        self.assertEqual(self.words[0xa220], 0x2c100001)
        self.assertEqual(self.target(0xa224, True), 0xa2b0)
        self.assertEqual(self.target(0xa2ac), 0xa400)
        self.assertEqual(self.words[0xa400], 0x3a000002)
        self.assertEqual(self.words[0xa20c], 0x2c100002)
        self.assertEqual(self.target(0x7ab8, True), 0x7ad8)
        self.assertEqual(self.words[0x7ad8], 0)

    def test_short_path(self):
        script = Path(__file__).with_name('checks_29.sh').read_text()
        self.assertIn('s29() {', script)
        self.assertIn('DYLD_LIBRARY_PATH=/s29:/SaharaCompat07/patched exec /s29/launchd-checkpoint', script)
        self.assertIn('0x00007ad8', script)
        self.assertNotIn('Sahara29', script)
