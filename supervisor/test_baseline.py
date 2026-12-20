"""Check the builder in memory without installing or executing the result."""
import hashlib
import unittest

from build_shellprobe import gen


class Baseline(unittest.TestCase):
    def test_08_supervisor(self):
        image, _, _, _ = gen(False, 'patched')
        self.assertEqual(
            hashlib.sha256(image).hexdigest(),
            '4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9',
        )
