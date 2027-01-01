"""Run with python3 -m unittest discover -s diagnostics."""
import struct
import unittest
import loop700 as s

HISTORY={0x80b0:0x48001ba1,0x80b4:0x48000068,0x811c:0x38600001,
         0x8120:0x48001941,0x8124:0x4bfffff8}

def regions(data):
    return [("__text",0x8094,data)]

def simulate(fork=81,wait=81,status=46<<8,sleeps=(0,0,0),ppid=2,pid=50,damage=None,write_error=-1,short=-1,keyboard=False,direct=False,branch=False,loop_return=False,inject=None,trace=None,exec_fail=False,fail=0,low=12):
    branch=branch or loop_return
    direct=direct or branch
    keyboard=keyboard or direct
    data=s.parent625(direct,branch,loop_return) if keyboard else s.lazy_code600()
    regs=[0]*32
    regs[1]=0x800000+low
    mem={}
    pc=s.START625 if keyboard else s.LAZY600_PC
    out=[]
    calls=[]
    sites=[]
    cmp=None
    for tick in range(250):
        assert s.LAZY600_PC<=pc<s.LAZY600_PC+len(data) and pc%4==0
        if trace is not None:trace.append(pc)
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
                if keyboard:
                    assert pc==(0x8094,0x80b0,0x80b8 if loop_return else 0x8120)[s.LAZY600_STUBS.index(target)]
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
                    assert out==(list((s.NOTES700 if loop_return else (s.NOTES675 if branch else s.NOTES650))[:1]) if direct else list((s.NOTES625 if keyboard else s.LAZY600_NOTES)[:2]))
                    sites.append(pc)
                    result=sleeps[len(sites)-1]; calls.append("sleep")
                    if inject:inject(len(sites),regs,mem)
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
                assert keyboard and fork==0 and calls==["fork"]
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

def run(**kw):
    return simulate(loop_return=True,**kw)

def replace_word(address,word):
    buf=bytearray(s.parent700())
    struct.pack_into(">I",buf,address-0x8094,word)
    return regions(bytes(buf))

class LoopReturn(unittest.TestCase):
    def test_01_historical_edges(self):
        r=regions(s.parent700())
        s.verify_loop700(r,HISTORY)
        for pc in (0x80b0,0x80b4,0x811c,0x8124):
            self.assertEqual(s.instruction(r,pc),HISTORY[pc])
        self.assertEqual(s.destination520(0x8124,s.instruction(r,0x8124),0),0x811c)
    def test_02_return_path(self):
        trace=[]
        self.assertEqual(run(trace=trace)[0],70)
        watched={0x80b0,0x80b4,0x811c,0x8120,0x80b8,0x80ec,0x8124,0x80f0,0x8198}
        lap=[0x811c,0x8120,0x80b8,0x80ec]
        self.assertEqual([pc for pc in trace if pc in watched],
                         [0x80b0,0x80b4]+(lap+[0x8124])*2+lap+[0x80f0,0x8198])
    def test_03_success_all_alignments(self):
        for n in range(16):
            self.assertEqual(run(low=n),(70,["fork","wait"]+["sleep"]*3,list(s.NOTES700),[0x80b8]*3))
    def test_04_count_sequence(self):
        seen=[]
        def record(i,r,mem):
            seen.append((i,r[30],mem[r[1]+92]))
        self.assertEqual(run(inject=record)[0],70)
        self.assertEqual(seen,[(1,3,3),(2,2,2),(3,1,1)])
    def test_05_reject_original_unbounded_call(self):
        self.assertRaises(s.Stop,s.verify_loop700,replace_word(0x8120,HISTORY[0x8120]),HISTORY)
    def test_06_reject_missing_evidence(self):
        for pc in HISTORY:
            h=HISTORY.copy()
            del h[pc]
            self.assertRaises(s.Stop,s.verify_loop700,regions(s.parent700()),h)
    def test_07_reject_modified_edges(self):
        for pc in (0x80b0,0x80b4,0x811c,0x8124):
            self.assertRaises(s.Stop,s.verify_loop700,replace_word(pc,HISTORY[pc]^4),HISTORY)
    def test_08_reject_gate_corruption(self):
        for pc in list(range(0x80b8,0x80f4,4))+[0x8198]:
            with self.subTest(pc=hex(pc)):
                self.assertRaises(s.Stop,s.verify_loop700,replace_word(pc,0x60000000),HISTORY)
    def test_09_reject_looping_exit(self):
        self.assertRaises(s.Stop,s.verify_loop700,replace_word(0x80f0,0x48000034),HISTORY)
    def test_10_counter_register_mismatch(self):
        for at in (1,2,3):
            def corrupt(i,r,mem):
                if i==at:r[30]+=1
            trace=[]
            self.assertEqual(run(trace=trace,inject=corrupt)[0],91)
            self.assertEqual(trace.count(0x8124),at-1)
    def test_11_counter_memory_mismatch(self):
        for at in (1,2,3):
            def corrupt(i,r,mem):
                if i==at:mem[r[1]+92]=0
            self.assertEqual(run(inject=corrupt)[0],91)
    def test_12_counter_out_of_range(self):
        for value in (-1,0,4,32767):
            def corrupt(i,r,mem):
                r[30]=mem[r[1]+92]=value
            self.assertEqual(run(inject=corrupt)[0],91)
    def test_13_interrupted_sleep(self):
        for i in range(3):
            trace=[]
            rc,calls,out,sites=run(trace=trace,sleeps=[int(i==j) for j in range(3)])
            self.assertEqual((rc,out,len(sites),trace.count(0x8124)),(90,[s.NOTES700[0]],i+1,i))
    def test_14_status_and_guard(self):
        for slot,error in ((56,89),(60,95)):
            def corrupt(i,r,mem):
                if i==3:mem[r[1]+slot]^=1
            self.assertEqual(run(inject=corrupt)[0],error)
    def test_15_missing_or_bad_exit(self):
        for value in (None,0,9,46,46<<8|1,47<<8,71<<8):
            rc,_,out,sites=run(status=value)
            self.assertEqual((rc,out,len(sites)),(89,[s.NOTES700[0]],3))
    def test_16_wait_register_limit(self):
        self.assertEqual(run(wait=82,status=46<<8)[0],70)
        self.assertEqual(run(wait=-1,status=None)[0],89)
        self.assertNotIn(b"PID",s.NOTES700[1])
    def test_17_context_and_fork(self):
        for opts in (dict(ppid=1),dict(ppid=3),dict(pid=2),dict(fail=20),dict(fail=39),dict(fork=-1)):
            rc,_,_,sites=run(**opts)
            self.assertEqual((rc,sites),(87,[]))
    def test_18_child_handoff(self):
        rc,calls,out,(path,argv,env)=run(fork=0)
        self.assertEqual((rc,calls,out),("exec",["fork"],[s.NOTES700[0]]))
        self.assertEqual((path,argv),(b"/s700/relay",[b"/s700/relay"]))
        self.assertEqual(env,simulate(branch=True,fork=0)[3][2])
        self.assertEqual(run(fork=0,exec_fail=True)[0],71)
    def test_19_marker_failures(self):
        for i in range(3):
            for k in ("short","write_error"):
                rc,_,_,sites=run(**{k:i})
                self.assertEqual((rc,len(sites)),(96+i,3 if i else 0))
