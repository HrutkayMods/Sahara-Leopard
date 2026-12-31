"""Synthetic fixtures only. No disk access or Apple images required."""
import unittest
from unittest.mock import patch
import startup400 as p

class Route(unittest.TestCase):
    def test_fences(self):
        spans=p.ctl_edits()
        self.assertEqual([o+4096 for o,a,b in spans[:-1]],
                         [0x8058,0x809c,0x80b4,0x8124,0x8194,0x8e94])
        for off,old,new in spans[:-1]:
            word=int.from_bytes(new,"big")
            if off+4096 in (0x8058,0x809c):
                self.assertEqual(word>>16,0x419e)
                width=16
            else:
                self.assertEqual(word>>26,18)
                width=26
            self.assertEqual(word&3,0)
            sign=1<<(width-1)
            disp=((word+sign)%(sign*2))-sign
            self.assertEqual(off+4096+disp,0x811c)
        self.assertEqual(spans[-1],(0xa7d4,b"/bin/sh\0",b"/s400/h\0"))
    def test_roundtrip(self):
        for edits,sz,check,sha in [(p.ctl_edits(),61280,p.verify_ctl,"CTL214"),
                                   (p.LD_EDITS,152656,p.verify_ld,"SLICE_HASH")]:
            buf=bytearray(sz)
            for off,old,new in edits:
                buf[off:off+len(old)]=old
            raw=bytes(buf)
            with patch.object(p,sha,p.digest(raw)):
                out=p.replace400(raw,edits)
                self.assertTrue(check(out))
                self.assertEqual(p.replace400(out,edits,True),raw)
                for i in [0,sz-1]+[o for o,a,b in edits]:
                    changed=out[:i]+bytes([out[i]^1])+out[i+1:]
                    self.assertRaises(p.Stop,check,changed)
                self.assertRaises(p.Stop,check,raw)
                self.assertRaises(p.Stop,check,out[:-1])
    def test_invalid_edits(self):
        for e in [[(2,b"A",b"B")],[(0,b"A",b"BB")],[(0,b"A",b"B"),(0,b"B",b"C")]]:
            self.assertRaises(p.Stop,p.replace400,b"A",e)

if __name__=="__main__":unittest.main()
