"""Check the 0.28 private rejection test without any system binaries."""
import unittest

import baseline
import plan_26
import plan_27
import plan_28
import prepare_route
import prepare_reply


class ReplyPlan(unittest.TestCase):
    def setUp(self):
        self.words = {a: new for a, old, new in plan_28.EDITS}

    def target(self, pc, opcode=16, link=0):
        word = self.words[pc]
        self.assertEqual(word >> 26, opcode)
        self.assertEqual(word & 3, link)
        sign = 1 << (15 if opcode == 16 else 25)
        return pc + (word & (sign - 4)) - (word & sign)

    def test_input(self):
        self.assertEqual(prepare_reply.STAGE, 'Sahara27')
        self.assertEqual(prepare_reply.FILES[0][1],
                         'ab5a1f43b3273ffe8f192e38338f4494c54c75207244ef1a3ac89a38731281b8')
        self.assertEqual(len(self.words), len(plan_28.EDITS))
        self.assertTrue(set(self.words).isdisjoint(baseline.TRAPS))
        previous = {a: new for a, old, new in plan_26.EDITS + plan_27.EDITS}
        for a, old, new in plan_28.EDITS:
            self.assertEqual(a % 4, 0)
            self.assertNotEqual(old, new)
            if a in previous:
                self.assertEqual(old, previous[a])

    def test_fixed_handler_only(self):
        self.assertEqual(prepare_reply.SAFE_IMPORTS, prepare_route.SAFE_IMPORTS)
        self.assertEqual(self.target(0xa424, 18), 0xa348)
        self.assertEqual(self.target(0xa360, 18), 0xa2f8)
        self.assertEqual(self.target(0xa304, 18, 1), 0x93a0)
        for pc in (0x2090, 0x6f10, 0x665c, 0x93c4, 0x93f0):
            self.assertEqual(self.words[pc], 0)
        self.assertTrue(set(self.words).isdisjoint((0xa188, 0xa1d0, 0xa41c, 0xa420)))

    def test_message_shape(self):
        self.assertEqual(self.words[0xa124], 0x281a0024)
        for site, offset, compare in [(0xa310, 4, 0x28000024),
                                      (0xa31c, 20, 0x2800538a),
                                      (0xa328, 32, 0x2c00fed1),
                                      (0xa334, 8, 0x2c000000)]:
            self.assertEqual(self.words[site], 0x801c0000 | offset)
            self.assertEqual(self.words[site + 4], compare)

    def test_distinct_stops(self):
        for i, site in enumerate((0xa30c, 0xa318, 0xa324, 0xa330, 0xa33c, 0xa350, 0xa35c)):
            failure = 0xa38c + 4 * i
            self.assertEqual(self.target(site), failure)
            self.assertEqual(self.words[failure], 0)

    def test_timeout_and_workers(self):
        self.assertEqual(self.words[0xa340], 0x3a000001)
        self.assertEqual(self.target(0xa344, 18), 0xa0a0)
        self.assertEqual(self.target(0x7ab8), 0x7ad4)
        self.assertEqual(self.words[0x7ad4], 0)
        self.assertNotIn(0x7ad0, self.words)
