"""Model the emitted PPC32 image without running any native clone software."""
import hashlib, io, os, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import startup170p as p

def simulate(pid=1, flag=b'-s', argc=2, fd=7, fail=None, error=5, short=False):
    data=p.image_check()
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
    pc=integer(p.BASE+28+56+192+16)
    cc=0
    numbers=[]
    output=bytearray()
    tries=[]
    copies=[]
    for step in range(600):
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
                regs[3]=regs[5]-int(short)
                output.extend(read(regs[4],regs[3]))
            elif n==59:
                tries.append((cstr(regs[3]),strings(regs[4]),strings(regs[5])))
                if fail!=n:return 'handoff',bytes(output),numbers,tries
            elif n==93:
                assert regs[3:8]==[0]*5 and pid==1
                return 'wait',bytes(output),numbers,tries
            elif n==1:
                assert pid!=1 and regs[3]==64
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
            self.assertTrue(output.startswith(b'S170P A:') and b'\nS170P B:' in output)
            self.assertEqual(tries,[(b'/sbin/launchd.s170',[b'/sbin/launchd',b'-s'],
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
    def test_tampering(self):
        with patch.object(p,'build_console',return_value=b'X'*8192):
            self.assertRaises(p.Stop,p.image_check)

if __name__=='__main__':unittest.main()
