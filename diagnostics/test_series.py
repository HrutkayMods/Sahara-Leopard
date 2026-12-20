"""Check the 0.31 series plan without running any Leopard executable."""
import subprocess
import unittest
from pathlib import Path

import baseline
import plan_26
import plan_27
import plan_28
import plan_29
import plan_30
import plan_31
import prepare_series
import prepare_replyport


class Series(unittest.TestCase):
    def setUp(self):
        self.words = {a: new for a, old, new in plan_31.EDITS}

    def target(self, pc, conditional=False, link=False):
        word = self.words[pc]
        self.assertEqual(word >> 26, 16 if conditional else 18)
        self.assertEqual(word & 3, int(link))
        sign = 1 << (15 if conditional else 25)
        return pc + (word & (sign - 4)) - (word & sign)

    def test_input(self):
        self.assertEqual(prepare_series.STAGE, 's30')
        self.assertEqual(prepare_series.FILES[0][1],
                         'ed9d0afd02e917777da9e3b1ef0f8a8fd548373a9573c23fa1fd29209d3f2a90')
        self.assertEqual(len(self.words), len(plan_31.EDITS))
        previous = {a: new for p in (plan_26, plan_27, plan_28, plan_29, plan_30)
                    for a, old, new in p.EDITS}
        for a, old, new in plan_31.EDITS:
            self.assertEqual(a % 4, 0)
            self.assertNotEqual(old, new)
            if a in previous:
                self.assertEqual(previous[a], old)

    def test_guards(self):
        self.assertEqual(prepare_series.SAFE_IMPORTS, prepare_replyport.SAFE_IMPORTS)
        self.assertTrue(set(self.words).isdisjoint(baseline.TRAPS))
        for pc in (0x2090, 0x6f10, 0x665c, 0x93c4, 0x93f0, 0xa304, 0xa060, 0xa080,
                   0xa188, 0xa1d0, 0xa174, 0xa180, 0xa1b8, 0xa1c4, 0x7ad8, 0x7adc, 0x9fbc, 0xa00c, 0xa068):
            self.assertNotIn(pc, self.words)
        self.assertEqual(self.target(0x7ab8, True), 0x7ae0)
        self.assertEqual(self.words[0x7ae0], 0)

    def test_request_sequence(self):
        self.assertEqual(self.target(0xa08c), 0x9fc0)
        self.assertEqual(self.words[0x9fc0], 0x39c05326)
        self.assertEqual(self.words[0xa010], 0x39ce0001)
        self.assertEqual(self.words[0xa014], 0x280e5336)
        self.assertEqual(self.words[0xa018] >> 16, 0x4180)
        self.assertEqual(self.target(0xa018, True), 0x9fc4)
        self.assertEqual(self.target(0xa01c, True), 0xa024)
        self.assertEqual(self.words[0xa024], 0)
        self.assertEqual(self.target(0xa020), 0xa400)

    def test_ids(self):
        self.assertEqual(self.words[0x9fc4], 0x3a6e0064)
        self.assertEqual(self.target(0x9fc8), 0xa3a8)
        self.assertEqual(self.words[0xa168], 0x380e0000)
        self.assertEqual(self.words[0xa294], 0x7c007000)
        for site in (0xa320, 0xa114):
            self.assertEqual(self.words[site], 0x7c009800)
        self.assertEqual(self.target(0xa2ac), 0xa010)

    def test_final_receive_phases(self):
        self.assertEqual(self.words[0xa0b8], 0x72000001)
        self.assertEqual(self.target(0xa0bc, True), 0xa1b8)
        self.assertEqual(self.words[0xa20c], 0x2c100003)
        self.assertEqual(self.target(0xa210, True), 0x9fcc)
        self.assertEqual(self.words[0x9fcc], 0x2c100002)
        self.assertEqual(self.target(0x9fd0, True), 0xa21c)
        self.assertEqual(self.words[0x9fd4], 0x3a000003)
        self.assertEqual(self.target(0x9fd8), 0xa0a0)
        for site in (0xa0bc, 0xa210, 0x9fd0, 0xa01c):
            self.assertEqual(self.words[site] >> 16, 0x4082)

    def test_short_commands(self):
        script = Path(__file__).with_name('c_31.sh')
        self.assertIn('exec /s31/launchd-checkpoint', script.read_text())
        self.assertIn('0x00007ae0', script.read_text())
        # Ordinary Bash child. The PID gate must stop a valid argument before mount.
        for args, hint in [([], 'Usage: s31 acc'), (['accepted'], 'Usage: s31 acc'),
                           (['acc', 'extra'], 'Usage: s31 acc'), (['acc'], 'Refusing exec')]:
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c',
                                     'source "$1" && shift && s31 "$@"', 'check',
                                     str(script)] + args, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(hint, result.stdout)
