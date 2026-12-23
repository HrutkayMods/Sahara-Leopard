"""Offline checks for the stage plans and the original read-only mount gates."""
import subprocess
import unittest
from pathlib import Path

import baseline
import plan_25a
import prepare_private


HERE = Path(__file__).resolve().parent
ROOT = 'root_device on / (hfs, local, read-only, journaled)'
DEV = 'devfs on /dev (devfs, local)'


class Checkpoints(unittest.TestCase):
    def test_25a_plan(self):
        edits = {address: new for address, old, new in plan_25a.EDITS}
        self.assertEqual(len(edits), len(plan_25a.EDITS))
        self.assertTrue(all(a % 4 == 0 for a in edits))
        self.assertTrue(set(edits).isdisjoint(baseline.TRAPS))
        self.assertNotIn(0x7ba0, edits)  # valid socket path
        self.assertEqual(edits[0x7ac8], 0)
        self.assertEqual(edits[0x11d08], 0)
        self.assertNotIn('_mach_msg', prepare_private.SAFE_IMPORTS)

    def test_mount_gate(self):
        for script in sorted(HERE.glob('checks_*.sh')) + sorted(HERE.glob('c_*.sh')):
            stage = script.stem.split('_')[1]
            self.assertIn(stage, ('25a', '26', '27', '28', '29', '30', '31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41',
                                  '42', '43', '44', '45', '46', '47', '48', '49', '50', '51', '52', '53',
                                  '54', '55', '56', '57', '58', '59', '60', '61',
                                  '62', '63', '64', '65', '66', '67', '68', '69', '70', '71', '79', '80', '81', '90', '91', '100', '101', '110', '111', '120', '121', '126'))
            # Only exercise the parser. Never call exec or a mount program.
            check = 'source "$1" && _sahara%s_mount_verify "$2"' % stage
            for mounts, expected in [
                (ROOT + '\n' + DEV, 0),
                (ROOT.replace('root_device', '/dev/disk1s3'), 0),
                ('', 2),
                (DEV, 2),
                (ROOT.replace('read-only, ', ''), 2),
                (ROOT.replace('hfs', 'ufs'), 2),
                (ROOT + '\n' + ROOT, 2),
                (ROOT + '\n/dev/disk2 on /Volumes/Extra (hfs, local)', 2),
            ]:
                with self.subTest(stage=stage, mounts=mounts):
                    result = subprocess.run(
                        ['bash', '--noprofile', '--norc', '-c', check,
                         'check', str(script), mounts],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    self.assertEqual(result.returncode, expected, result.stderr)


if __name__ == '__main__':
    unittest.main()
