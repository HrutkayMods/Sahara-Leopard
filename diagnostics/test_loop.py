"""Check the public 0.26 edit plan without a Leopard disk."""
import unittest

import baseline
import plan_25a
import plan_26
import prepare_loop


class LoopPlan(unittest.TestCase):
    def setUp(self):
        self.edits = {address: new for address, old, new in plan_26.EDITS}

    def test_input_is_25a(self):
        previous = {address: new for address, old, new in plan_25a.EDITS}
        self.assertEqual(len(self.edits), len(plan_26.EDITS))
        self.assertTrue(set(self.edits).isdisjoint(baseline.TRAPS))
        self.assertEqual(prepare_loop.STAGE, 'Sahara25a')
        for address, old, new in plan_26.EDITS:
            self.assertEqual(address % 4, 0)
            self.assertNotEqual(old, new)
            if address in previous:
                self.assertEqual(old, previous[address])

    def test_both_calls_target_mach_msg(self):
        for site in (0xa188, 0xa1d0):
            word = self.edits[site]
            self.assertEqual(word & 0xfc000003, 0x48000001)
            self.assertEqual(site + (word & 0x03fffffc), 0x1b394)

    def test_timeouts_and_dispatch_guard(self):
        self.assertEqual(self.edits[0xa174], 0x38800011)  # send with timeout
        self.assertEqual(self.edits[0xa180], 0x39000000)  # no wait
        self.assertEqual(self.edits[0xa1b8], 0x38800102)  # receive with timeout
        self.assertEqual(self.edits[0xa1c4], 0x39000019)  # 25 ms
        self.assertEqual(self.edits[0xa304], 0)           # no callback

    def test_new_stop(self):
        self.assertEqual(self.edits[0x7ab8], 0x41820014)
        self.assertEqual(self.edits[0x7acc], 0)
        self.assertNotIn(0x7ac8, self.edits)
