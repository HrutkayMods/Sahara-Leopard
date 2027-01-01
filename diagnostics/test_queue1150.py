"""Run python3 -B -m unittest test_queue1150 from diagnostics."""
import unittest
import queue1150 as m
from event1050 import Stop

NOP=0x60000000
def branch(a,b):
    return 0x48000001|((b-a)&0x3fffffc)

TIMER=(0,-7,17,1,60,0)
SIGNAL=(15,-6,1,0,0,0)
def event_fixture1150():
    def li(d,val,a=0):return (14<<26)|(d<<21)|(a<<16)|(val&65535)
    def store(op,d,off):return (op<<26)|(d<<21)|(1<<16)|off
    def move(d,s):return (31<<26)|(s<<21)|(d<<16)|(s<<11)|888
    def build(args):
        seq=[]
        for pos,val,op in zip([80,84,86,88,92,96],args,[36,44,44,36,36,36]):
            seq.extend([li(10,val),store(op,10,pos)])
        seq.extend([move(3,26),li(4,80,1),li(5,1),li(6,0),li(7,0),li(8,0)])
        return seq
    code={0x8194:branch(0x8194,0x9710),0x8198:0x2f83ffff,0x819c:move(26,3),
          0x81a0:0x40be0024,0x81a4:branch(0x81a4,0x6490)}
    names={0x8194:'_kqueue'}
    for pc,spec in [(0x81c4,TIMER),(0x8220,SIGNAL)]:
        for w in build(spec):
            code[pc]=w
            pc+=4
        code[pc]=branch(pc,0x9700)
        names[pc]='_kevent'
        code[pc+4]=0x2f83ffff
        code[pc+8]=0x40be000c
        code[pc+12]=branch(pc+12,0x6490)
    code[0x827c]=branch(0x827c,0x9780)
    names[0x827c]='_signal'
    return code,names

class QueueMap(unittest.TestCase):
    def setUp(self):self.code,self.names=event_fixture1150()
    def sim(self,fd=3,answers=(0,0)):
        return m.run1150(self.code,self.names,fd,answers)
    def test_151_timer(self):self.assertEqual(self.sim()[0][0][2],TIMER)
    def test_152_signal(self):self.assertEqual(self.sim()[0][1][2],SIGNAL)
    def test_153_descriptor(self):
        for fd in [0,1,3,19,512]:
            for item in self.sim(fd)[0]:
                self.assertTrue(item[3])
                self.assertEqual(item[1],(fd,m.MODELSP+80,1,0,0,0))
    def test_154_error_fd(self):self.assertEqual(self.sim(-1),([],0x81a4,'local-6490'))
    def test_155_timer_failed(self):
        e,pc,why=self.sim(3,(-1,))
        self.assertEqual((len(e),pc,why),(1,0x8218,'local-6490'))
    def test_156_signal_failed(self):
        e,pc,why=self.sim(3,(0,-1))
        self.assertEqual((len(e),pc,why),(2,0x8274,'local-6490'))
    def test_157_stop(self):self.assertEqual(self.sim()[1:],(0x827c,'_signal'))
    def test_158_no_reply(self):self.assertEqual(self.sim(3,())[2],'no simulated result')
    def test_159_no_reuse(self):
        self.code[0x8224]=NOP
        self.assertIsNone(self.sim()[0][1][2])
    def test_160_missing_filter(self):
        self.code[0x81d0]=NOP
        self.assertFalse(self.sim()[0][0][3])
    def test_161_unaligned(self):
        self.assertIsNone(m.event1150({},m.MODELSP+1))
        self.assertFalse(m.stack1150(0x90610051,{1:m.MODELSP},{}))
    def test_162_range(self):
        self.assertFalse(m.stack1150(0x90610200,{1:m.MODELSP},{}))
    def test_163_endian(self):
        mem={}
        self.assertTrue(m.stack1150(0x90610050,{1:m.MODELSP,3:0x12345678},mem))
        self.assertEqual([mem[m.MODELSP+n] for n in range(80,84)],[18,52,86,120])
    def test_164_signed(self):
        r={1:m.MODELSP,3:0xfffffff9}
        mem={}
        m.stack1150(0xb0610050,r,mem)
        m.stack1150(0xa8810050,r,mem)
        self.assertEqual(r[4],0xfffffff9)
    def test_165_unknown(self):
        self.code[0x81c4]=0
        self.assertEqual(self.sim()[2],'unsupported instruction')
    def test_166_jump(self):
        self.code[0x81c4]=0x48000000
        self.assertEqual(self.sim()[2],'loop')
    def test_167_branch(self):
        self.code[0x8198]=NOP
        self.assertEqual(self.sim()[2],'unknown condition')
    def test_168_missing_memory(self):
        self.code[0x81c4]=0x80620000
        self.assertEqual(self.sim()[2],'unresolved memory')
    def test_169_boundary(self):
        del self.code[0x8198]
        self.assertEqual(self.sim()[2],'boundary')
    def test_170_changed_call(self):
        self.names[0x8194]='_other'
        self.assertRaises(Stop,self.sim)
    def test_171_wrong_count(self):
        self.code[0x81fc]=0x38a00002
        self.assertFalse(self.sim()[0][0][3])
    def test_172_bad_descriptor(self):self.assertRaises(Stop,self.sim,-2)
    def test_173_same_layout(self):
        self.assertEqual(sum('reference=match' in row for row in m.analyze1150(self.code,self.names)),4)
    def test_174_changed_interval(self):
        self.code[0x81e4]=0x39400001
        self.assertEqual(self.sim()[0][0][2][4],1)
        self.assertEqual(sum('reference=match' in row for row in m.analyze1150(self.code,self.names)),2)
    def test_175_stop_before_signal(self):
        self.code[0x827c]=branch(0x827c,0x9710)
        self.names[0x827c]="_kevent"
        events,at,why=self.sim(3,(0,0,0))
        self.assertEqual((len(events),at,why),(2,0x827c,"_kevent"))
