"""Run python3 -B -m unittest test_event1050 in diagnostics."""
import unittest
import event1050 as m


def branch(a,b):
    return 0x48000001|((b-a)&0x3fffffc)

def mem(at,*ops):
    return [('__text',at,m.words(*ops))]
NOP=0x60000000
RET=0x4e800020

CMP=0x2c03ffff
BNE=0x40820040
VZERO=0x100004c4
STORE=0x7c0001ce
def model(*ops):
    return dict(zip(range(0xcbc0,0xcc00,4),list(ops)+[NOP]*16))
def pair():
    code=model(CMP,BNE)
    code[m.WAIT]=branch(m.WAIT,0x15000)
    for start,stores in m.GROUPS:
        code[start]=VZERO
        for p in stores:code[p]=STORE
    return [mem(p,w)[0] for p,w in sorted(code.items())],{0x15000:b'_wait4$UNIX2003'}

class WaitPaths(unittest.TestCase):
    def test_76_xor(self):
        self.assertEqual(m.veczero(VZERO|(3<<16)|(3<<11)),'vxor')
        self.assertIsNone(m.veczero(VZERO|(3<<11)))
    def test_77_splat(self):
        for xo in [0x30c,0x34c,0x38c]:
            self.assertEqual(m.veczero(0x10000000|xo),'splat0')
            self.assertIsNone(m.veczero(0x10010000|xo))
    def test_78_unknown_op(self):
        self.assertIsNone(m.veczero(0x10000000))
        self.assertIsNone(m.veczero(STORE))
    def test_79_stvx(self):
        self.assertIn('(0+r2)&~15',m.desc(0,STORE|(2<<11),{}))
        self.assertIn('(r1+r0)',m.desc(0,STORE|(1<<16),{}))
    def test_80_spr(self):
        for x in [339,467]:
            self.assertEqual(m.spr((31<<26)|(8<<11)|(x<<1)),256)
        self.assertIsNone(m.spr(STORE))
    def test_81_failed(self):
        self.assertEqual(m.route(model(CMP,BNE),{},-1)[0],'reaches cc00')
    def test_82_success(self):
        self.assertIn('cc04',m.route(model(CMP,BNE),{},3)[0])
    def test_83_zero(self):
        self.assertIn('cc04',m.route(model(CMP,BNE),{},0)[0])
    def test_84_alternate_cr(self):
        code=model(CMP|(7<<23),BNE|(28<<16))
        self.assertIn('cc04',m.route(code,{},42)[0])
        self.assertIn('unknown',m.route(model(CMP,BNE|(28<<16)),{},42)[0])
    def test_85_reverse(self):
        self.assertIn('cc04',m.route(model(CMP,0x41820040),{},-1)[0])
    def test_86_unsigned(self):
        self.assertEqual(m.comparison(0xffffffff,0xffff,True),(False,True,False,None))
        self.assertEqual(m.comparison(0xffffffff,-1,False)[2],True)
    def test_87_move(self):
        self.assertIn('cc08',m.route(model(0x7c641b78,0x2c04ffff,BNE),{},1)[0])
    def test_88_wrap(self):
        self.assertIn('reaches',m.route(model(0x34630001,BNE),{},-1)[0])
    def test_89_load(self):
        self.assertIn('unknown',m.route(model(0x80610008,CMP,BNE),{},1)[0])
    def test_90_callee(self):
        self.assertIn('unknown',m.route(model(CMP,0x48000101,BNE),{},1)[0])
        self.assertIn('terminal',m.route(model(0x48000101),{0xcbc0:'_exit'},1)[0])
    def test_91_unmodeled(self):
        self.assertIn('unmodeled',m.route(model(RET),{},-1)[0])
    def test_92_loop(self):
        self.assertIn('loop',m.route(model(0x48000000),{},3)[0])
    def test_93_ctr_so(self):
        self.assertIsNone(m.decide(16,0,{}))
        self.assertIsNone(m.decide(12,3,{0:m.comparison(1,0,False)}))
    def test_94_split(self):
        p=m.FIRST-4
        code={p:0x40820000|(m.WAIT-p),m.FIRST:NOP,m.WAIT:NOP}
        self.assertEqual(m.splits(code,{}),[(p,m.FIRST,m.WAIT)])
    def test_95_no_split(self):
        code={m.FIRST:branch(m.FIRST,m.WAIT)&~1}
        self.assertNotIn(m.FIRST,m.ancestors(code,{},m.WAIT,m.FIRST))
    def test_96_strings(self):
        self.assertEqual(m.clues([(0x12345,b'Reaping')],{0xca00:0x38602345},'Reaping'),('12345','ca00'))
        self.assertEqual(m.clues([],{},'Reaping'),('-','-'))
    def test_97_map(self):
        r,s=pair()
        out=m.wait_review(r,s,[])
        self.assertTrue(any('r3=-1 reaches cc00' in row for row in out))
        self.assertTrue(any('same-source stores=cc10,cc24,cc2c,cc30' in row for row in out))
    def test_98_missing(self):
        r,s=pair()
        self.assertRaises(m.Stop,m.wait_review,r[:-1],s,[])
    def test_99_wrong_wait(self):
        r,s=pair()
        self.assertRaises(m.Stop,m.wait_review,r,{0x15000:b'_waitpid'},[])
    def test_100_extra_vector(self):
        r,s=pair()
        self.assertRaises(m.Stop,m.wait_review,r+mem(0x2100,VZERO),s,[])
