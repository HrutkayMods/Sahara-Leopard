"""Check the 0.30 reply-port plan without running any Leopard executable."""
import subprocess
import unittest
from pathlib import Path

import baseline
import plan_26
import plan_27
import plan_28
import plan_29
import plan_30
import prepare_replyport
import prepare_roundtrip


class ReplyPort(unittest.TestCase):
    def setUp(self):
        self.words = {a: new for a, old, new in plan_30.EDITS}

    def target(self, pc, conditional=False, link=False):
        word = self.words[pc]
        self.assertEqual(word >> 26, 16 if conditional else 18)
        self.assertEqual(word & 3, int(link))
        sign = 1 << (15 if conditional else 25)
        return pc + (word & (sign - 4)) - (word & sign)

    def test_input(self):
        self.assertEqual(prepare_replyport.STAGE, 's29')
        self.assertEqual(prepare_replyport.FILES[0][1],
                         '5cb08a30c54c6abed62106f7de8810aca23fc482aa408d6576578ac691ba2574')
        self.assertEqual(len(self.words), len(plan_30.EDITS))
        previous = {a: new for p in (plan_26, plan_27, plan_28, plan_29)
                    for a, old, new in p.EDITS}
        for a, old, new in plan_30.EDITS:
            self.assertEqual(a % 4, 0)
            self.assertNotEqual(old, new)
            if a in previous:
                self.assertEqual(previous[a], old)

    def test_guards(self):
        self.assertEqual(prepare_replyport.SAFE_IMPORTS, prepare_roundtrip.SAFE_IMPORTS)
        self.assertTrue(set(self.words).isdisjoint(baseline.TRAPS))
        for pc in (0x2090, 0x6f10, 0x665c, 0x93c4, 0x93f0, 0xa304, 0xa060, 0xa080,
                   0xa188, 0xa1d0, 0xa174, 0xa180, 0xa1b8, 0xa1c4, 0x7ad8):
            self.assertNotIn(pc, self.words)
        self.assertEqual(self.target(0x7ab8, True), 0x7adc)
        self.assertEqual(self.words[0x7adc], 0)

    def test_allocate_distinct_receive_right(self):
        self.assertEqual(self.target(0xa148), 0xa064)
        self.assertEqual(self.words[0xa064], 0x387c000c)
        self.assertEqual(self.target(0xa068, link=True), 0x7c08)
        self.assertEqual(self.target(0xa070, True), 0xa090)
        self.assertEqual(self.words[0xa074], 0x81fc000c)
        self.assertEqual(self.target(0xa07c, True), 0xa084)
        self.assertEqual(self.words[0xa084], 0x7c0f8800)
        self.assertEqual(self.target(0xa088, True), 0xa098)
        for pc in (0xa090, 0xa098, 0xa09c):
            self.assertEqual(self.words[pc], 0)

    def test_preserve_reply_header(self):
        self.assertEqual(self.words[0xa3ac], 0x38001413)
        self.assertEqual(self.words[0xa160], 0x91fc000c)
        for site in (0xa34c, 0xa338, 0xa238):
            self.assertEqual(self.words[site], 0x7c007800)
        self.assertEqual(self.words[0xa364], 0x801c0000)
        self.assertEqual(self.words[0xa368], 0x28000011)
        self.assertEqual(self.target(0xa36c, True), 0xa09c)

    def test_receive_selection(self):
        self.assertEqual(self.target(0xa1b0), 0xa1e8)
        self.assertEqual(self.words[0xa1ec], 0x7de77b78)
        self.assertEqual(self.target(0xa1f0), 0xa0b8)
        self.assertEqual(self.words[0xa0b8], 0x2c100001)
        self.assertEqual(self.target(0xa0bc, True), 0xa1b8)
        self.assertEqual(self.target(0xa0c0), 0xa1b4)

    def test_short_commands(self):
        script = Path(__file__).with_name('c_30.sh')
        self.assertIn('exec /s30/launchd-checkpoint', script.read_text())
        self.assertIn('0x00007adc', script.read_text())
        # Ordinary Bash child. The PID gate must stop a valid argument before mount.
        for args, hint in [([], 'Usage: s30 acc'), (['accepted'], 'Usage: s30 acc'),
                           (['acc', 'extra'], 'Usage: s30 acc'), (['acc'], 'Refusing exec')]:
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c',
                                     'source "$1" && shift && s30 "$@"', 'check',
                                     str(script)] + args, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(hint, result.stdout)
