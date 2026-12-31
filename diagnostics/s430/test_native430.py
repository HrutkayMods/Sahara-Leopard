"""Model the emitted PPC32 image without running any native clone software."""
import hashlib, io, os, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import stage430 as p

def simulate(pid=42,parent=2,words=(b'-sh',),terminator=0,low=0,short_write=0,fail=None):
    data=p.relay_image()
    sp=0x100000+low
    regs=[0]*32
    regs[1]=sp
    mem={}
    def put(addr,v):
        for i,b in enumerate(v):mem[addr+i]=b
    def read(addr,n):
        if p.PBASE<=addr<p.PBASE+p.PPAGE:
            assert addr+n<=p.PBASE+p.PPAGE
            return data[addr-p.PBASE:addr-p.PBASE+n]
        return bytes(mem[addr+i] for i in range(n))
    def integer(addr):return int.from_bytes(read(addr,4),'big')
    def cstr(a):return data[a-p.PBASE:].split(b'\0',1)[0]
    def strings(a):
        items=[]
        for i in range(16):
            x=integer(a+4*i)
            if not x:return items
            items.append(cstr(x))
        raise AssertionError('missing terminator')
    put(sp,struct.pack(">I",len(words)))
    for i,w in enumerate(words):
        pos=sp+256+96*i
        put(sp+4+i*4,struct.pack(">I",pos if w is not None else 0))
        if w is not None:
            assert len(w)<96
            put(pos,w+b'\0')
    put(sp+4+len(words)*4,struct.pack(">I",terminator))
    pc=integer(p.PBASE+28+56+192+16)
    cc=0
    numbers=[]
    output=bytearray()
    tries=[]
    for step in range(1200):
        assert p.PBASE+p.PENTRY<=pc<p.PBASE+p.PDATA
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
            elif n==4:
                assert regs[3]==1
                regs[3]=regs[5]-int(numbers.count(4)==short_write)
                output.extend(read(regs[4],regs[3]))
            elif n==59:
                tries.append((cstr(regs[3]),strings(regs[4]),strings(regs[5])))
                if fail!=n:return 'handoff',bytes(output),numbers,tries
            elif n==1:return regs[3],bytes(output),numbers,tries
            else:raise AssertionError(n)
            if fail==n:
                regs[3]=5
                pc+=4
            else:pc+=8
            continue
        else:raise AssertionError(hex(ins))
        pc+=4
    raise AssertionError('no termination')

class Native(unittest.TestCase):
    def test_format(self):
        data=p.relay_image()
        self.assertEqual(hashlib.sha256(data).hexdigest(),'2492da266c6bdb3e59db7ab34adc6162642ce064375dd3eb24731aee9ac577df')
        self.assertEqual(len(data),8192)
        self.assertEqual(p.header(data,2),(0,[]))
        self.assertEqual(struct.unpack_from('>7I',data),(0xfeedface,18,0,2,3,424,1))
        self.assertEqual(struct.unpack_from('>2I',data,28+56+40),(5,5))
        for key in [b'/sbin/',b'/dev/console',b'launchctl',b'launchd']:
            self.assertNotIn(key+b'\0',data)
    def test_dispatch(self):
        for pid in [3,35,12345,0x01020304]:
            for low in (0,4,8,12):
                rc,out,nums,calls=simulate(pid=pid,low=low)
                self.assertEqual(rc,'handoff')
                self.assertEqual(out,b'S430 PPC %08x\n'%pid)
                self.assertEqual(nums,[39,20]+[4]*6+[59])
                self.assertEqual(len(calls),1)
                path,args,env=calls[0]
                self.assertEqual(path,b'/bin/bash')
                self.assertEqual(args,[b'-sh',b'--noprofile',b'--norc',b'--noediting',b'-i',b'+m'])
                self.assertEqual(env,[
                    b'DYLD_LIBRARY_PATH=/SaharaCompat07/patched',b'DYLD_SHARED_REGION=avoid',
                    b'DYLD_NO_FIX_PREBINDING=1',b'PATH=/usr/bin:/bin:/usr/sbin:/sbin',
                    b'HOME=/dev',b'HISTFILE=/dev/null',b'TERM=dumb',b'ENV=/s430/login.sh',
                    b'S430_PARENT=2',b'S430_STEP=relay',b'PS1=S430 ERROR - press Control-D once> '])
    def test_bad_argv(self):
        for kw in [dict(words=x) for x in [(),(None,),(b'sh',),(b'-shx',),(b'',),(b'-s',),(b'-sh',b'-s')]]+[dict(terminator=4)]:
            self.assertEqual(simulate(**kw),(64,b'S430 REJECT\n',[39,4,1],[]))
    def test_context(self):
        for kw in [dict(parent=1),dict(parent=3),dict(parent=0),dict(pid=1),dict(pid=2),dict(pid=0)]:
            rc,out,nums,calls=simulate(**kw)
            self.assertEqual((rc,out,calls),(70,b'',[]))
    def test_errors(self):
        for n in (39,20,4):
            rc,out,nums,calls=simulate(fail=n)
            self.assertEqual((rc,calls),(70,[]))
        for n in range(1,7):
            rc,out,nums,calls=simulate(short_write=n)
            self.assertEqual((rc,calls),(70,[]))
        rc,out,nums,calls=simulate(fail=59)
        self.assertEqual(rc,71)
        self.assertEqual(len(calls),1)
