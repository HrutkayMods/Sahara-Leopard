"""Synthetic signal and hostname cases. Run with Python 3 unittest."""
import struct
import unittest
from pathlib import Path
import hostname1250 as m


def branch(a,b):
    return 0x48000001 | ((b-a) & 0x3fffffc)


class SignalMap(unittest.TestCase):
    def setUp(self):
        self.c={0x829c:0x3860000f,0x82a0:0x38800001,0x82a4:branch(0x82a4,0x9780),
                0x82a8:0x2f83ffff,0x82ac:0x40be0024,0x82cc:branch(0x82cc,0x6490),
                0x82d0:0x3ce00001,0x82d4:0x38610040,0x82d8:0x38800002,
                0x82dc:0x38a00000,0x82e0:0x38e70000|(-17996&65535),
                0x82e4:0x38c00000,0x82e8:0x3900000a,0x82ec:branch(0x82ec,0x9800)}
        for pc in range(0x82b0,0x82cc,4):self.c[pc]=0x38600001
        self.names={0x82a4:'_signal',0x82ec:'_sysctl'}
    def run_case(self,n=0):return m.signal1225(self.c,self.names,n)
    def bad(self,pc,w,n=0):
        self.c[pc]=w
        self.assertRaises(m.Stop,self.run_case,n)
    def test_201_error(self):self.assertEqual(self.run_case(m.MASK),((15,1),0x82cc,None))
    def test_202_default(self):self.assertEqual(self.run_case(),((15,1),0x82ec,(m.MODELSP+64,2,0,0,47540,10)))
    def test_203_ignore(self):self.assertEqual(self.run_case(1),self.run_case())
    def test_204_address(self):self.assertEqual(self.run_case(0xff004000),self.run_case())
    def test_205_overflow(self):self.assertRaises(m.Stop,self.run_case,1<<32)
    def test_206_signal(self):self.bad(0x829c,0x38600009)
    def test_207_disposition(self):self.bad(0x82a0,0x38800000)
    def test_208_link(self):self.bad(0x82a4,self.c[0x82a4]^1)
    def test_209_symbol(self):
        self.names[0x82a4]='_kill'
        self.assertRaises(m.Stop,self.run_case)
    def test_210_compare(self):self.bad(0x82a8,0x2f830000)
    def test_211_reverse(self):self.bad(0x82ac,0x419e0024)
    def test_212_dest(self):self.bad(0x82ac,0x40be0020)
    def test_213_error_dest(self):self.bad(0x82cc,branch(0x82cc,0x648c),m.MASK)
    def test_214_name(self):self.bad(0x82d4,0x38610044)
    def test_215_count(self):self.bad(0x82d8,0x38800003)
    def test_216_old(self):self.bad(0x82dc,0x38a00001)
    def test_217_old_len(self):self.bad(0x82e4,0x38c00001)
    def test_218_new(self):self.bad(0x82e0,self.c[0x82e0]^1)
    def test_219_new_len(self):self.bad(0x82e8,0x3900000b)
    def test_220_sysctl(self):
        self.names[0x82ec]='_socket'
        self.assertRaises(m.Stop,self.run_case)
    def test_221_known(self):self.assertEqual(m.label1225([(9,b'xlocalhost\0')],10),'localhost with NUL')
    def test_222_unknown(self):
        for raw in [b'localhost',b'localhost!',b'secret\0']:
            self.assertEqual(m.label1225([(10,raw)],10),'unresolved')
    def test_223_context(self):
        self.c[0x8050]=0x90610040
        self.assertTrue(any('8050 stw r3 64(r1)' in s for s in m.report1225(self.c,self.names,[])))
    def test_224_indirect_call_rejected(self):
        self.bad(0x82a4,0x4e800421)
    def test_225_no_live_api(self):
        src=Path(m.__file__).read_text()
        for token in ('lib.kevent','lib.kqueue','ct.CDLL','signal.signal(','os.kill(','os.system(','os.execv(','os.fork('):
            self.assertNotIn(token,src)

class HostnameMap(unittest.TestCase):
    def setUp(self):
        m0=SignalMap()
        m0.setUp()
        self.c,self.names=m0.c,m0.names
        self.c.update({0x802c:0x3d200001,0x8030:0x7c7d1b78,0x8034:0x3929bff8,0x8038:0x90010008,
                       0x803c:0x9421fec0,0x8040:0x80490000,0x8044:0x80690004,
                       0x8048:0x90410040,0x804c:0x90610044,0x81cc:0x3be00000})
        self.maps=[(0xbff4,m.words(0,1,10))]
        self.strings=[(0xb9b4,b'localhost\x00')]
        self.names[0x8354]='_socket'
        seq=[0x2f83ffff,0x40be0024,0x3c600001,0x3c800001,0x3cc00001,0x38a00580,
             0x3863aea0,0x3884aeb4,0x38c6b9c0,branch(0x8314,0x6490),
             0x3c006c6f,0x38600002,0x93e10094,0x93e1007c,0x93e10080,0x93e10084,
             0x93e10088,0x93e1008c,0x93e10090,0x60003000,0x38800002,0x38a00000,
             0x90010078,0x3b610078,0x3b210098,branch(0x8354,0x9890)]
        for i,w in enumerate(seq):self.c[0x82f0+4*i]=w
    def report(self):return '\n'.join(m.report1250(self.c,self.names,self.strings,self.maps))
    def bad(self,pc,w):
        self.c[pc]=w
        self.assertRaises(m.Stop,self.report)
    def test_226_pair(self):self.assertEqual(m.pair1250(self.c,self.maps),(0xbff8,(1,10)))
    def test_227_direct(self):
        self.c[0x8034]=0x61291000
        self.assertEqual(m.origin1250(self.c,self.maps),0x11000)
    def test_228_pointer(self):
        self.c[0x8034]=0x8129a010
        self.maps.append((0xa010,m.words(0xbff8)))
        self.assertIn('CTL_KERN/KERN_HOSTNAME matches',self.report())
    def test_229_transfer(self):
        self.c[0x8034]=0x48000004
        self.assertIn('unresolved',self.report())
    def test_230_register_lost(self):
        self.c[0x8034]=0x7d2802a6
        self.assertIn('REVIEW',self.report())
    def test_231_endian(self):
        self.maps=[(0xbff8,struct.pack('<II',1,10))]
        self.assertIn('differs',self.report())
    def test_232_overlapping(self):
        self.maps*=2
        self.assertIn('REVIEW',self.report())
    def test_233_truncated(self):
        self.maps=[(0xbff8,m.words(1))]
        self.assertIn('unresolved',self.report())
    def test_234_alignment(self):self.assertIsNone(m.read1250(self.maps,0xbff5,2))
    def test_235_frame(self):self.bad(0x803c,0x9421fed0)
    def test_236_source(self):self.bad(0x8040,0x80480000)
    def test_237_store(self):self.bad(0x804c,0x90610040)
    def test_238_terminator(self):
        self.strings=[(0xb9b4,b'localhost!')]
        self.assertRaises(m.Stop,self.report)
    def test_239_failure(self):self.assertEqual(m.next1250(self.c,self.names,-1),(0x8314,None))
    def test_240_success(self):self.assertEqual(m.next1250(self.c,self.names,0),(0x8354,(2,2,0)))
    def test_241_other_result(self):self.assertRaises(m.Stop,m.next1250,self.c,self.names,1)
    def test_242_branch(self):self.bad(0x82f4,0x40be0028)
    def test_243_wrong_handler(self):self.bad(0x8314,branch(0x8314,0x6480))
    def test_244_bad_zero(self):self.bad(0x81cc,0x3be00001)
    def test_245_stack_bounds(self):self.bad(0x8320,0x93e10044)
    def test_246_bad_label(self):self.bad(0x833c,0x60003100)
    def test_247_socket_type(self):self.bad(0x8340,0x38800001)
    def test_248_socket_symbol(self):
        self.names[0x8354]='_ioctl'
        self.assertRaises(m.Stop,self.report)
    def test_249_missing_store(self):self.bad(0x8324,0x93e10094)
    def test_250_full(self):
        out=self.report()
        for word in ['(1,10)','localhost','8314','8354','lo0','socket(2, 2, 0)']:
            self.assertIn(word,out)
        self.assertNotIn('REVIEW',out)
