"""Model the emitted PPC32 image without running any native clone software."""
import hashlib, io, os, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import startup212 as p

def simulate(pid=1, flag=b'-s', argc=2, fd=7, fail=None, error=5, short=False, marker=False, parent=1, words=(), terminator=0, short_write=0):
    data=p.marker_check() if marker else p.image_check()
    sp=0x100000
    regs=[0]*32
    regs[1]=sp
    mem={}
    def put(addr,v):
        for i,b in enumerate(v):mem[addr+i]=b
    def read(addr,n):
        if p.BASE<=addr<p.BASE+p.PAGE:
            assert addr+n<=p.BASE+p.PAGE
            return data[addr-p.BASE:addr-p.BASE+n]
        return bytes(mem[addr+i] for i in range(n))
    def integer(addr):return int.from_bytes(read(addr,4),'big')
    def cstr(a):return data[a-p.BASE:].split(b'\0',1)[0]
    def strings(a):
        items=[]
        for i in range(8):
            x=integer(a+4*i)
            if not x:return items
            items.append(cstr(x))
        raise AssertionError('missing terminator')
    put(sp,struct.pack('>4I',argc,sp+64,sp+120 if flag is not None else 0,0))
    put(sp+64,b'/sbin/launchd\0')
    if flag is not None:put(sp+120,flag+b'\0')
    if marker:
        put(sp,struct.pack(">I",len(words)))
        for i,w in enumerate(words):
            pos=sp+256+96*i
            put(sp+4+i*4,struct.pack(">I",pos if w is not None else 0))
            if w is not None:
                assert len(w)<96
                put(pos,w+b'\0')
        put(sp+4+len(words)*4,struct.pack(">I",terminator))
    pc=integer(p.BASE+28+56+192+16)
    cc=0
    numbers=[]
    output=bytearray()
    tries=[]
    copies=[]
    for step in range(1200):
        assert p.BASE+p.ENTRY<=pc<p.BASE+p.DATA
        ins=integer(pc)
        op=ins>>26
        reg=(ins>>21)&31
        a=(ins>>16)&31
        imm=struct.unpack('>h',struct.pack('>H',ins&65535))[0]
        if op==14:regs[reg]=((regs[a] if a else 0)+imm)&0xffffffff
        elif op==7:regs[reg]=(regs[a]*imm)&0xffffffff
        elif op==32:regs[reg]=integer(regs[a]+imm)
        elif op==34:regs[reg]=read(regs[a]+imm,1)[0]
        elif op==36:
            assert a==1 and imm==32
            put(regs[a]+imm,struct.pack('>I',regs[reg]))
        elif op==11:cc=regs[a]-imm
        elif op==16:
            assert (reg,a) in [(12,0),(12,2),(4,2)]
            t=cc==0 if a==2 else cc<0
            if t==(reg==12):
                pc+=imm
                continue
        elif op==18:
            dist=ins&0x3fffffc
            pc+=dist-(1<<26) if dist&(1<<25) else dist
            continue
        elif ins==0x44000002:
            n=regs[0]
            numbers.append(n)
            if n==20:regs[3]=pid
            elif n==39:regs[3]=parent
            elif n==5:
                assert cstr(regs[3])==b'/dev/console' and regs[4:6]==[2,0]
                regs[3]=fd
            elif n==90:
                assert regs[3]==fd
                copies.append(regs[4])
                regs[3]=regs[4]
            elif n==6:assert regs[3]==fd and fd>2
            elif n==4:
                assert copies==[0,1,2] and regs[3]==1
                regs[3]=regs[5]-int(short or numbers.count(4)==short_write)
                output.extend(read(regs[4],regs[3]))
            elif n==59:
                tries.append((cstr(regs[3]),strings(regs[4]),strings(regs[5])))
                if fail!=n:return 'handoff',bytes(output),numbers,tries
            elif n==93:
                assert regs[3:8]==[0]*5 and (pid==1 or marker)
                return 'wait',bytes(output),numbers,tries
            elif n==1:
                assert (pid!=1 or marker) and regs[3]==64
                return 'exit',bytes(output),numbers,tries
            else:raise AssertionError(n)
            if fail==n:
                regs[3]=error
                pc+=4
            else:pc+=8
            continue
        else:raise AssertionError(hex(ins))
        pc+=4
    raise AssertionError('no termination')

class Console(unittest.TestCase):
    def test_fixed_image(self):
        data=p.image_check()
        self.assertEqual(len(data),8192)
        self.assertEqual(p.header(data,2),(0,[]))
        self.assertEqual(struct.unpack_from('>7I',data),(0xfeedface,18,0,2,3,424,1))
        self.assertEqual(struct.unpack_from('>2I',data,28+56+40),(5,5))
        self.assertNotIn(b'/bin/sh\0',data)
        self.assertIn(b'DYLD_LIBRARY_PATH',data)
        self.assertIn(b'DYLD_SHARED_REGION',data)
    def test_exact_handoff(self):
        for fd in (0,1,2,3,8):
            result,output,nums,tries=simulate(fd=fd)
            self.assertEqual(result,'handoff')
            self.assertEqual(nums,[20,5,90,90,90]+([6] if fd>2 else [])+[4,4,59])
            self.assertTrue(output.startswith(b'S212P A:') and b'\nS212P B:' in output)
            self.assertEqual(tries,[(b'/sbin/launchd.s212',[b'/sbin/launchd',b'-s'],
                [b'DYLD_PRINT_LIBRARIES=1',b'DYLD_PRINT_INITIALIZERS=1',
                 b'DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched',b'DYLD_SHARED_REGION=avoid',
                 b'DYLD_NO_FIX_PREBINDING=1'])])
    def test_no_single(self):
        for argc,flag in [(1,None),(2,None),(3,b'-s'),(2,b'-v'),(2,b'-sv'),(2,b''),(2,b's')]:
            r,o,t,e=simulate(argc=argc,flag=flag)
            self.assertTrue(r=='wait' and b'No handoff.' in o and not e)
    def test_not_pid1(self):
        for pid in (2,101,65530):
            self.assertEqual(simulate(pid=pid),('exit',b'',[20,1],[]))
    def test_syscall_errors(self):
        for n in (5,90,6,4):
            r,o,t,e=simulate(fail=n)
            self.assertEqual((r,e),('wait',[]))
        self.assertEqual(simulate(short=True)[0],'wait')
    def test_exec_errors(self):
        for error in (1,2,8,13,86,255,256):
            r,o,t,e=simulate(fail=59,error=error)
            self.assertEqual(r,'wait')
            self.assertEqual(len(e),1)
            self.assertTrue(o.endswith(('errno 0x%08x\n'%error).encode()))
    predicted=(b'/sbin/lctl.212',b'bootstrap',b'-S',b'System',b'-s')
    def child(self,words,**params):
        r,o,t,e=simulate(pid=8,marker=True,words=words,**params)
        self.assertEqual(r,'wait')
        self.assertFalse(e)
        self.assertTrue(o.startswith(b'S212P C: launchctl path reached. Parent PID 1.\n'))
        self.assertTrue(o.endswith(b'S212P HOLD. Diagnostic child only. Photograph screen.\n'))
        self.assertIn(b'S212P argc=0x%08x\n'%len(words),o)
        self.assertEqual(o.count(b'S212P D:'),1)
        expected=tuple(words)==self.predicted and not params.get('terminator')
        self.assertEqual(b'all five arguments matched.' in o,expected)
        self.assertEqual(b'different argument layout.' in o,not expected)
        self.assertNotIn(59,t)
        return o,t
    def test_child(self):
        self.assertNotIn(b'DYLD',p.marker_check())
        for fd in (0,1,2,7):
            o,t=self.child(self.predicted,fd=fd)
            self.assertEqual(t,[20,39,5,90,90,90]+([6] if fd>2 else [])+[4]*14+[93])
            for i,w in enumerate(self.predicted):
                self.assertIn(b'S212P argv[%d] = %s\n'%(i,w),o)
    def test_lengths(self):
        for count in (0,1,2,3,4,5,6,7,13,257):
            words=(self.predicted+(b"unprinted",)*count)[:count]
            o,t=self.child(words)
            self.assertEqual(o.count(b'argv['),min(5,count))
            self.assertNotIn(b'unprinted',o)
    def test_other(self):
        for i,word in enumerate(self.predicted):
            for alt in (None,b'',word[:-1],word+b'X',b'untrusted\ntext',b'\xff',word.upper()+b'x'):
                words=list(self.predicted)
                words[i]=alt
                o,t=self.child(words)
                self.assertIn(b'S212P argv[%d] = %s\n'%(i,b'<null>' if alt is None else b'<other>'),o)
                self.assertNotIn(b'untrusted',o)
                self.assertNotIn(b'\xff',o)
    def test_previous(self):
        o,t=self.child([b'/bin/launchctl',b'bootstrap',b'SingleUser'])
        self.assertIn(b'argv[0] = /bin/launchctl\n',o)
        self.assertIn(b'argv[2] = SingleUser\n',o)
        self.assertNotIn(b'argv[3]',o)
    def test_alternates(self):
        for first in (b'/bin/launchctl',b'launchctl'):
            o,t=self.child((first,)+self.predicted[1:])
            self.assertIn(b'argv[0] = '+first+b'\n',o)
        self.child(self.predicted,terminator=1)
    def test_no_echo(self):
        o,t=self.child([b'not-for-console']*5)
        self.assertEqual(o.count(b'<other>'),5)
        self.assertNotIn(b'not-for-console',o)
    def test_partial_write(self):
        for cut in range(1,15):
            r,o,t,e=simulate(pid=3,marker=True,words=self.predicted,short_write=cut)
            self.assertEqual((r,t.count(4),t[-1],e),('wait',cut,93,[]))
            self.assertNotIn(b'Photograph screen.\n',o)
    def test_parent_constraints(self):
        for pid,parent,fail in ((1,0,None),(5,2,None),(10,1,39),(20,1,20)):
            r,o,t,e=simulate(pid=pid,marker=True,parent=parent,fail=fail)
            self.assertTrue(r=='exit' and not e and not o and 5 not in t)
    def test_marker_errors(self):
        for n in (5,90,6,4):
            r,o,t,e=simulate(pid=5,marker=True,fail=n)
            self.assertTrue(r=='wait' and not e and 59 not in t)
        with patch.object(p,'build_console',return_value=p.image_check()):
            self.assertRaises(p.Stop,p.marker_check)
    def test_tampering(self):
        with patch.object(p,'build_console',return_value=b'X'*8192):
            self.assertRaises(p.Stop,p.image_check)

if __name__=='__main__':unittest.main()
