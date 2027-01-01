"""Independent PPC simulation."""
import struct,unittest
import lazy600 as s

def run(fork=81,wait=81,status=46<<8,sleeps=(0,0,0),ppid=2,pid=50,damage=None,write_error=-1,short=-1):
    data=s.lazy_code600()
    regs=[0]*32
    regs[1]=0x80000c
    mem={}
    pc=s.LAZY600_PC
    out=[]
    calls=[]
    sites=[]
    cmp=None
    for tick in range(250):
        w=struct.unpack_from(">I",data,pc-s.LAZY600_PC)[0]
        op=w>>26; d=(w>>21)&31; a=(w>>16)&31
        imm=(w&65535)-65536*bool(w&32768)
        nxt=pc+4
        if op==21:
            assert d==a==1 and w&65535==54
            regs[1]&=~15
        elif op==37:
            assert d==a==1 and imm==-128
            regs[1]+=imm
        elif op==14:
            regs[d]=(regs[a] if a else 0)+imm
        elif op==15:
            assert a==0
            regs[d]=imm<<16
        elif op==24:
            regs[a]=regs[d]|(w&65535)
        elif op==36:
            mem[regs[a]+imm]=regs[d]
        elif op==32:
            regs[d]=mem[regs[a]+imm]
        elif op==11:
            cmp=regs[a]-imm
        elif op==31 and w&2047==0:
            cmp=regs[a]-regs[(w>>11)&31]
        elif op==16:
            assert a in (0,2) and d in (4,12) and cmp is not None
            flag=cmp<0 if a==0 else cmp==0
            if flag==(d==12):nxt=pc+imm
        elif op==18:
            target=pc+(((w&0x3fffffc)^0x2000000)-0x2000000)
            if w&1:
                assert target in s.LAZY600_STUBS
                assert regs[1]==0x800000-128
                if target==s.LAZY600_STUBS[0]:
                    assert not calls
                    calls.append("fork"); result=fork
                elif target==s.LAZY600_STUBS[1]:
                    assert calls==["fork"] and regs[3:6]==[fork,regs[1]+56,0]
                    assert mem[regs[4]]==-1
                    if status is not None:mem[regs[4]]=status
                    calls.append("wait"); result=wait
                else:
                    assert calls[:2]==["fork","wait"] and regs[3]==1
                    assert out==list(s.LAZY600_NOTES[:2])
                    sites.append(pc)
                    result=sleeps[len(sites)-1]; calls.append("sleep")
                    if damage=="counter":regs[30]+=1
                    if damage in (56,60,84):mem[regs[1]+damage]^=1
                # External functions return to the BL continuation and
                # may destroy volatile registers and condition fields.
                regs[3:13]=[result]+[None]*9
                cmp=None
            else:nxt=target
        elif w==0x44000002:
            if regs[0]==1:return regs[3],calls,out,sites
            if regs[0] in (39,20):
                regs[3]=ppid if regs[0]==39 else pid
                nxt+=4
            else:
                assert regs[0]==4 and regs[3]==1
                off=regs[4]-s.LAZY600_PC
                n=len(out)
                out.append(data[off:off+regs[5]])
                regs[3]=regs[5]-int(n==short)
                regs[4:13]=[None]*9
                if n!=write_error:nxt+=4
        else:raise AssertionError(hex(w))
        pc=nxt
    raise AssertionError("Unbounded diagnostic")

class Lazy600(unittest.TestCase):
    def test_success(self):
        rc,calls,out,sites=run()
        self.assertEqual((rc,calls,out),(60,["fork","wait","sleep","sleep","sleep"],list(s.LAZY600_NOTES)))
        self.assertEqual(len(set(sites)),1)
    def test_child(self):
        self.assertEqual(run(fork=0),(46,["fork"],[s.LAZY600_NOTES[0]],[]))
    def test_guard_parent(self):
        for opts in (dict(ppid=1),dict(ppid=3),dict(pid=2)):
            self.assertEqual(run(**opts),(87,[],[],[]))
    def test_fork_wait_fail(self):
        self.assertEqual(run(fork=-1)[0],87)
        for val in (-1,0,82):
            self.assertEqual(run(wait=val)[:3],(88,["fork","wait"],[s.LAZY600_NOTES[0]]))
    def test_status(self):
        for val in (None,0,46,47<<8,46<<8|1):
            self.assertEqual(run(status=val)[0],89)
    def test_sleep_fail(self):
        for i in range(3):
            self.assertEqual(run(sleeps=tuple(int(j==i) for j in range(3)))[0],90)
    def test_guard(self):
        for slot in (56,60,84):
            self.assertEqual(run(damage=slot)[0],95)
        self.assertEqual(run(damage="counter")[0],91)
    def test_write_errors(self):
        for i in range(3):
            self.assertEqual(run(write_error=i)[0],96+i)
            self.assertEqual(run(short=i)[0],96+i)
