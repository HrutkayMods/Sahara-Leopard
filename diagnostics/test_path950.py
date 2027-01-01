"""Synthetic PowerPC paths. No system binaries or test disk required."""
import struct
import unittest

import path950 as m

def branch(a,b):
    return 0x48000001|((b-a)&0x3fffffc)

def fixture(delay=3,how=0,skip=0x60000000):
    stubs={0x1800:b'_sync',0x1810:b'_sleep$UNIX2003',0x1820:b'_reboot'}
    words=[branch(0x1300,0x1800),skip,0x38600000+delay,branch(0x130c,0x1810),0x38600000+how,branch(0x1314,0x1820)]
    return [('__text',0x1300,struct.pack('>6I',*words))],stubs

def matches(**kw):
    code,stubs=fixture(**kw)
    return m.triplets(code,m.calls(code,stubs))

class Review(unittest.TestCase):
    def test_01_forward(self):self.assertEqual(m.direct(8,branch(8,48)),48)
    def test_02_reverse(self):self.assertEqual(m.direct(48,branch(48,8)),8)
    def test_03_absolute(self):self.assertIsNone(m.direct(0,0x48000003))
    def test_04_other(self):self.assertIsNone(m.direct(12,0x60000000))
    def test_05_no_arg(self):self.assertIsNone(m.const_arg(fixture()[0],0x1300))
    def test_06_immediate(self):self.assertEqual(m.const_arg(fixture()[0],0x130c),3)
    def test_07_symbols(self):
        self.assertEqual(m.calls(*fixture()),[(0x1300,'_sync',True),(0x130c,'_sleep',True),(0x1314,'_reboot',True)])
    def test_08_sequence(self):self.assertEqual(matches(),[(0x1300,0x130c,0x1314)])
    def test_09_wrong_delay(self):self.assertEqual(matches(delay=1),[])
    def test_10_wrong_action(self):self.assertEqual(matches(how=1),[])
    def test_11_jump(self):self.assertEqual(matches(skip=0x48000004),[])
    def test_12_condition(self):self.assertEqual(matches(skip=0x41820008),[])
    def test_13_return(self):self.assertEqual(matches(skip=0x4e800020),[])
    def test_14_no_symbols(self):self.assertEqual(m.calls(fixture()[0],{}),[])
def mem(at,*ops):
    return [('__text',at,m.words(*ops))]
NOP=0x60000000
RET=0x4e800020

class PathCheck(unittest.TestCase):
    def test_26_conditional(self):
        self.assertEqual(m.edges(0x100,0x40820010),[0x104,0x110])
    def test_27_negative(self):
        self.assertEqual(m.edges(0x100,0x4182fff0),[0x104,0xf0])
    def test_28_unconditional(self):
        self.assertEqual(m.edges(0x8124,0x4bfffff8),[0x811c])
    def test_29_return(self):
        self.assertEqual(m.edges(16,RET),[])
        self.assertEqual(m.edges(16,0x4e800420),[])
    def test_30_call(self):
        self.assertEqual(m.edges(16,branch(16,200)),[20])
    def test_31_syscall(self):
        self.assertEqual(m.edges(16,0x44000002),[20,24])
    def test_32_cycle(self):
        self.assertEqual(m.walk(mem(8,NOP,0x4bfffffc,NOP),8,16,8,16),[])
    def test_33_missing(self):
        self.assertEqual(m.walk(mem(8,NOP),8,12,8,12),[])
    def test_34_require(self):
        self.assertEqual(m.gates(mem(8,NOP,NOP,RET),8,16,8,16,[12]),([8,12,16],[12]))
    def test_35_alternate(self):
        self.assertEqual(m.gates(mem(8,0x40820008,NOP,RET),8,16,8,16,[12]),([8,16],[]))
    def test_36_block(self):
        self.assertEqual(m.gates(mem(8,NOP,NOP,RET),8,16,8,16,[12],[12]),([],[]))
    def test_37_limit(self):
        self.assertEqual(m.walk(mem(8,NOP,NOP,RET),8,16,8,12),[])
    def test_38_pointer(self):
        r=mem(20,0x3c600001,0x3863b7d4,NOP)
        self.assertEqual(m.propagate(r,[20,24,28],{28:'_execl'})[0][1],0xb7d4)
    def test_39_console(self):
        self.assertEqual(m.string_name([(0xb800,b'xx/dev/console\0')],0xb802),'/dev/console')
    def test_40_suffix(self):
        self.assertEqual(m.string_name([(0xb800,b'/dev/console2\0')],0xb800),'?')
    def test_41_signal(self):
        r=mem(8,0x39207000,0x91210040,0x38810040,0x38600004,NOP)
        self.assertEqual(m.propagate(r,[8,12,16,20,24],{24:'_sigaction'})[0],(24,4,0x70000040,0x7000))
    def test_42_clobber(self):
        r=mem(8,0x38600004,branch(12,80),NOP)
        self.assertIsNone(m.propagate(r,[8,12,16],{16:'_sigaction'})[0][1])
    def test_43_volatile(self):
        r=mem(8,0x38600004,0x80610000,NOP)
        self.assertIsNone(m.propagate(r,[8,12,16],{16:'_sigaction'})[0][1])
    def test_46_delay(self):
        r=mem(0x7174,NOP,0x38600003,branch(0x717c,0x9000),0x38600000,branch(0x7184,0x9010))
        self.assertIn('2 steps',m.delay_context(r,{0x717c:'_sleep',0x7184:'_reboot'})[0])
    def test_47_signals(self):
        r=mem(0x7aac,0x39207000,0x91210040,0x38810040,0x38600004,NOP)
        self.assertIn('signal=4/ILL stack-handler=7000',m.signals(r,{0x7abc:'_sigaction'})[0])
    def test_50_child(self):
        data=[NOP]*((0x8e94-0x8094)//4)
        def setat(pc,w):data[(pc-0x8094)//4]=w
        setat(0x8094,branch(0x8094,0x95c0))
        setat(0x8098,0x2c030000)
        setat(0x809c,0x4182008c)
        setat(0x811c,0x38600001)
        setat(0x8124,0x4bfffff8)
        setat(0x8144,0x48000000+(0x8db4-0x8144))
        names={0x8120:'_sleep',0x8134:'_revoke',0x8140:'_open',0x8db4:'_login_tty',0x8e90:'_execl'}
        for p in names:setat(p,branch(p,0x9900))
        rows=m.console(mem(0x8094,*data),[(0xb700,b'/dev/console\0')],names)
        self.assertIn('8134 8140 8db4',rows[2])
