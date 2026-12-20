"""Offline checks of 0.27 changes relative to the hardware-tested 0.26 plan."""
import unittest

import baseline
import plan_26
import plan_27
import prepare_route


class RoutePlan(unittest.TestCase):
    def setUp(self):
        self.edits = {address: new for address, old, new in plan_27.EDITS}
        self.before = {address: old for address, old, new in plan_27.EDITS}

    def target(self, pc):
        word = self.edits[pc]
        self.assertIn(word >> 26, (16, 18))
        self.assertEqual(word & 3, 0)
        width = 16 if word >> 26 == 16 else 26
        sign = 1 << (width - 1)
        return pc + (word & (sign - 1)) - (word & sign)

    def test_baseline(self):
        self.assertEqual(prepare_route.STAGE, 'Sahara26')
        self.assertEqual(len(self.edits), len(plan_27.EDITS))
        self.assertTrue(set(self.edits).isdisjoint(baseline.TRAPS))
        previous = {a: new for a, old, new in plan_26.EDITS}
        for addr in self.edits.keys() & previous.keys():
            self.assertEqual(previous[addr], self.before[addr])
        self.assertEqual(previous[0xa304], 0)
        self.assertNotIn(0xa304, self.edits)

    def test_guarded_lookup(self):
        self.assertEqual(self.target(0xa29c), 0xa3f4)
        self.assertEqual(self.target(0xa3f8), 0xa408)
        self.assertEqual(self.target(0xa410), 0xa2c0)
        self.assertEqual(self.edits[0xa2dc], self.before[0xa410])
        self.assertEqual(self.target(0xa2e0), 0xa414)
        self.assertEqual(self.edits[0xa41c], 0x281f93a0)

    def test_failure_stops(self):
        for site, failure in [(0xa2c8, 0xa250), (0xa2d8, 0xa254),
                              (0xa418, 0xa258), (0xa420, 0xa25c)]:
            self.assertEqual(self.target(site), failure)
            self.assertEqual(self.edits[failure], 0)
        self.assertEqual(self.edits[0xa3fc], 0)

    def test_timeout_and_marker_path(self):
        self.assertEqual(self.edits[0xa424], 0x3a000001)
        self.assertEqual(self.target(0xa428), 0xa0a0)
        self.assertEqual(self.target(0x7ab8), 0x7ad0)
        self.assertEqual(self.edits[0x7ad0], 0)
        self.assertNotIn(0x7acc, self.edits)
