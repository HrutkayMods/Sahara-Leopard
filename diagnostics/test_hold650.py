"""Instruction-level tests for the 6.5.0 keyboard parent.

All OS and library calls are simulated. No process is launched.
"""
import struct
import unittest
import hold650 as s

def simulate(fork=81,wait=81,status=46<<8,sleeps=(0,0,0),ppid=2,pid=50,damage=None,write_error=-1,short=-1,direct=True,exec_fail=False,fail=0,low=12):
    data=s.parent650() if direct else s.parent625()
    regs=[0]*32
    regs[1]=0x800000+low
    mem={}
    pc=s.START625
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
                assert pc==(0x8094,0x80b0,0x8120)[s.LAZY600_STUBS.index(target)]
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
                    assert out==(list(s.NOTES650[:1]) if direct else list(s.NOTES625[:2]))
                    sites.append(pc)
                    result=sleeps[len(sites)-1]; calls.append("sleep")
                    if damage=="counter":regs[30]+=1
                    if damage in (56,60,80,84,92):mem[regs[1]+damage]^=1
                # External functions return to the BL continuation and
                # may destroy volatile registers and condition fields.
                regs[3:13]=[result]+[None]*9
                cmp=None
            else:nxt=target
        elif w==0x44000002:
            if regs[0]==1:return regs[3],calls,out,sites
            if regs[0]==59:
                assert fork==0 and calls==["fork"]
                if exec_fail:
                    pc=nxt
                    continue
                def string(p):
                    assert s.LAZY600_PC<p<s.LAZY600_PC+len(data)
                    i=p-s.LAZY600_PC
                    return data[i:data.index(0,i)]
                def strings(p):
                    assert p%4==0 and p>s.LAZY600_PC
                    result=[]
                    for j in range(6):
                        v=struct.unpack_from(">I",data,p+4*j-s.LAZY600_PC)[0]
                        if not v:return result
                        result.append(string(v))
                    raise AssertionError("missing terminator")
                return "exec",calls,out,(string(regs[3]),strings(regs[4]),strings(regs[5]))
            if regs[0] in (39,20):
                if regs[0]==fail:
                    pc=nxt
                    continue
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

def run(**options):
    return simulate(direct=True,**options)

class Direct(unittest.TestCase):
    def test_01_call_sites(self):
        code=s.parent650()
        self.assertLessEqual(len(code),0x8400-0x8094)
        for site,target in ((0x8094,0x95c0),(0x80b0,0x9c50),(0x8120,0x9a60)):
            self.assertEqual(struct.unpack_from(">I",code,site-0x8094)[0],0x48000001+target-site)
    def test_02_direct_path(self):
        code=s.parent650()
        self.assertEqual(struct.unpack_from(">I",code,0x80b4-0x8094)[0],0x48000064)
        self.assertEqual(struct.unpack_from(">3I",code,0x8118-0x8094),(0x90610054,0x38600001,0x48001941))
    def test_03_success_alignment(self):
        for i in range(16):
            self.assertEqual(run(low=i),(65,["fork","wait"]+["sleep"]*3,list(s.NOTES650),[0x8120]*3))
    def test_04_context(self):
        for opt in (dict(ppid=1),dict(ppid=3),dict(pid=2),dict(fail=20),dict(fail=39)):
            self.assertEqual(run(**opt),(87,[],[],[]))
    def test_05_fork_error(self):
        self.assertEqual(run(fork=-1),(87,["fork"],list(s.NOTES650[:1]),[]))
    def test_06_relay_path(self):
        rc,calls,out,(path,argv,env)=run(fork=0)
        self.assertEqual((rc,calls,out),("exec",["fork"],list(s.NOTES650[:1])))
        self.assertEqual((path,argv),(b"/s650/relay",[b"/s650/relay"]))
        self.assertEqual(env,simulate(direct=False,fork=0)[3][-1])
    def test_07_failed_exec(self):
        self.assertEqual(run(fork=0,exec_fail=True)[0],71)
        self.assertEqual(run(status=71<<8)[0],89)
    def test_08_wait_checked_after_sleep(self):
        for value in (-1,0,82,65536+81):
            self.assertEqual(run(wait=value),(88,["fork","wait"]+["sleep"]*3,list(s.NOTES650[:1]),[0x8120]*3))
    def test_09_bad_status_after_sleep(self):
        for value in (None,0,9,46,46<<8|1,47<<8):
            rc,calls,out,sites=run(status=value)
            self.assertEqual((rc,out,sites),(89,list(s.NOTES650[:1]),[0x8120]*3))
    def test_10_sleep_failure_priority(self):
        for i in range(3):
            rc,calls,out,sites=run(wait=-1,sleeps=[int(i==n) for n in range(3)])
            self.assertEqual((rc,out,sites),(90,list(s.NOTES650[:1]),[0x8120]*(i+1)))
    def test_11_counter_damage(self):
        for slot in ("counter",92):
            self.assertEqual(run(damage=slot)[0],91)
    def test_12_pid_damage(self):
        for slot in (80,84):
            self.assertEqual(run(damage=slot)[0],88)
    def test_13_guard_and_status(self):
        self.assertEqual(run(damage=56)[0],89)
        self.assertEqual(run(damage=60)[0],95)
    def test_14_marker_writes(self):
        for i in range(3):
            for kw in ("write_error","short"):
                rc,calls,out,sites=run(**{kw:i})
                self.assertEqual(rc,96+i)
                self.assertEqual(len(sites),3 if i else 0)
    def test_before_and_after_wait(self):
        before=simulate(direct=False, wait=82)
        after=simulate(direct=True, wait=82)
        self.assertEqual((before[0],before[3]),(88,[]))
        self.assertEqual((after[0],after[3]),(88,[0x8120]*3))
