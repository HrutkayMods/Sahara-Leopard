"""Run with python3 -m unittest discover -s diagnostics."""
import struct
import hashlib
import unittest
import loop700 as s

HISTORY={0x80b0:0x48001ba1,0x80b4:0x48000068,0x811c:0x38600001,
         0x8120:0x48001941,0x8124:0x4bfffff8}

def regions(data):
    return [("__text",0x8094,data)]

def simulate(fork=81,wait=81,status=46<<8,sleeps=(0,0,0),ppid=2,pid=50,damage=None,write_error=-1,short=-1,keyboard=False,direct=False,branch=False,loop_return=False,inject=None,trace=None,exec_fail=False,fail=0,low=12,warm=False,first=77,reaped=77,initial=47<<8,early=None,twin=False,after=False,second=False,login=False):
    second=second or login
    after=after or second
    twin=twin or after
    warm=warm or twin
    loop_return=loop_return or warm
    branch=branch or loop_return
    direct=direct or branch
    keyboard=keyboard or direct
    data=s.parent625(direct,branch,loop_return,warm,twin,after,second,login) if keyboard else s.lazy_code600()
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
            if w==0x80640000:
                assert second and regs[4]%4==0 and s.LAZY600_PC<=regs[4]<s.LAZY600_PC+len(data)-3
                regs[d]=struct.unpack_from(">I",data,regs[4]-s.LAZY600_PC)[0]
            else:regs[d]=mem[regs[a]+imm]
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
                fixed=len(calls)>=5 if after else warm and len(calls)<2
                if fixed:
                    if after:assert pc==[0x8208,0x8224][len(calls)-5]
                    else:assert pc==[0x81fc,0x8218][len(calls)]
                elif keyboard:
                    assert pc==(0x8094,0x80b0,0x80b8 if loop_return else 0x8120)[s.LAZY600_STUBS.index(target)]
                assert regs[1]==0x800000-128
                prefix=(["fork","wait"]+["sleep"]*3 if fixed else []) if after else (["fork","wait"] if warm and not fixed else [])
                if target==s.LAZY600_STUBS[0]:
                    assert calls==prefix
                    calls.append("fork"); result=first if fixed else fork
                elif target==s.LAZY600_STUBS[1]:
                    assert calls==prefix+["fork"]
                    assert regs[3:6]==[first if fixed else fork,regs[1]+56,0]
                    assert mem[regs[4]]==-1
                    v=initial if fixed else status
                    if v is not None:mem[regs[4]]=v
                    if fixed and early:early(regs,mem)
                    calls.append("wait"); result=reaped if fixed else wait
                else:
                    assert calls[:2]==["fork","wait"] and regs[3]==1
                    assert out==(list((s.NOTES850 if login==850 else s.NOTES825 if login else s.NOTES800 if second else s.NOTES775 if after else s.NOTES750 if twin else s.NOTES725 if warm else s.NOTES700 if loop_return else (s.NOTES675 if branch else s.NOTES650))[:1]) if direct else list((s.NOTES625 if keyboard else s.LAZY600_NOTES)[:2]))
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
                if second and len(calls)>1:
                    assert first==0 and calls==["fork","wait","sleep","sleep","sleep","fork"]
                else:
                    assert keyboard and fork==0 and calls==(["fork","wait","fork"] if warm and not after else ["fork"])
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

def warm_run(**kw):
    return simulate(warm=True,**kw)

class WarmWait(unittest.TestCase):
    def test_01_call_order(self):
        for low in range(16):
            self.assertEqual(warm_run(low=low),(72,["fork","wait"]*2+["sleep"]*3,list(s.NOTES725),[0x80b8]*3))
    def test_02_bounded_path(self):
        trace=[]
        self.assertEqual(warm_run(trace=trace)[0],72)
        watched=[0x81fc,0x8218,0x8240,0x8244,0x8248,0x8094,0x80b0,0x80b4]
        self.assertEqual([pc for pc in trace if pc in watched],watched)
        self.assertEqual([trace.count(x) for x in (0x811c,0x8124,0x8198)],[3,2,1])
    def test_03_fixed_child_exit(self):
        self.assertEqual(warm_run(first=0),(47,["fork"],[s.NOTES725[0]],[]))
    def test_04_first_fork_error(self):
        self.assertEqual(warm_run(first=-1),(82,["fork"],[s.NOTES725[0]],[]))
    def test_05_wrong_first_wait_pid(self):
        for n in (-1,0,76,78,81):
            self.assertEqual(warm_run(reaped=n),(83,["fork","wait"],[s.NOTES725[0]],[]))
    def test_06_first_status_rejection(self):
        for n in (None,0,47,46<<8,47<<8|1,9,0x12f00):
            self.assertEqual(warm_run(initial=n),(84,["fork","wait"],[s.NOTES725[0]],[]))
    def test_07_first_guard_damage(self):
        def damage(r,m):m[r[1]+60]^=1
        self.assertEqual(warm_run(early=damage),(85,["fork","wait"],[s.NOTES725[0]],[]))
    def test_08_saved_pid_damage(self):
        def damage(r,m):m[r[1]+80]^=1
        self.assertEqual(warm_run(early=damage)[0],83)
    def test_09_no_fixed_pid_assumption(self):
        for n in (4,12,3333,99999):
            self.assertEqual(warm_run(first=n,reaped=n,fork=n+1,wait=n+1)[0],72)
    def test_10_keyboard_fork_failure(self):
        self.assertEqual(warm_run(fork=-1),(87,["fork","wait","fork"],[s.NOTES725[0]],[]))
    def test_11_keyboard_exec(self):
        rc,calls,out,(path,args,env)=warm_run(fork=0)
        self.assertEqual((rc,calls,out),("exec",["fork","wait","fork"],[s.NOTES725[0]]))
        self.assertEqual((path,args),(b"/s725/relay",[b"/s725/relay"]))
        self.assertEqual(env,simulate(loop_return=True,fork=0)[3][2])
    def test_12_exec_error(self):
        self.assertEqual(warm_run(fork=0,exec_fail=True)[0],71)
    def test_13_second_status_freshness(self):
        for value in (None,47<<8,0,46,46<<8|1):
            rc,_,out,sites=warm_run(status=value)
            self.assertEqual((rc,out,len(sites)),(89,[s.NOTES725[0]],3))
    def test_14_lost_second_wait_register(self):
        self.assertEqual(warm_run(wait=-1,status=None)[0],89)
        self.assertEqual(warm_run(wait=77,status=46<<8)[0],72)
    def test_15_sleep_interruption(self):
        for j in range(3):
            rc,_,out,sites=warm_run(sleeps=[int(i==j) for i in range(3)])
            self.assertEqual((rc,len(sites),out),(90,j+1,[s.NOTES725[0]]))
    def test_16_late_damage(self):
        for offset,error in ((56,89),(60,95),(92,91)):
            def flip(i,r,m):
                if i==3:m[r[1]+offset]^=1
            self.assertEqual(warm_run(inject=flip)[0],error)
    def test_17_parent_context(self):
        for opts in (dict(ppid=1),dict(ppid=3),dict(pid=2),dict(fail=20),dict(fail=39)):
            self.assertEqual(warm_run(**opts),(87,[],[],[]))
    def test_18_write_failures(self):
        for i in range(3):
            for k in ("short","write_error"):
                self.assertEqual(warm_run(**{k:i})[0],96+i)
    def test_19_branch_and_layout(self):
        data=s.parent725()
        self.assertLessEqual(len(data),s.LAZY600_END-s.LAZY600_PC)
        s.verify_loop700(regions(data),HISTORY)
        self.assertRaises(s.Stop,s.parent625,True,True,False,True)
        self.assertEqual(hashlib.sha256(s.parent700()).hexdigest(),"5b344c80f74e38a6988469d3f15c4d6aa036bb173fa6d56367a7d95a2e8b38aa")

def twin_run(**kw):
    return simulate(twin=True,**kw)

class TwinWait(unittest.TestCase):
    def test_01_full_sequence(self):
        for low in range(16):
            self.assertEqual(twin_run(low=low),(75,["fork","wait"]*2+["sleep"]*3,list(s.NOTES750),[0x80b8]*3))
    def test_02_save_before_sleep(self):
        trace=[]
        self.assertEqual(twin_run(trace=trace)[0],75)
        watched=[0x81fc,0x8218,0x8248,0x824c,0x8250,0x8094,0x80b0,0x80b4,0x8118]
        end=[0x80f0,0x8114,0x8198]
        lap=[0x811c,0x80b8]
        self.assertEqual([p for p in trace if p in watched+lap+[0x8124]+end],
                         watched+(lap+[0x8124])*2+lap+end)
    def test_03_preserved_across_calls(self):
        saved=[]
        def inspect(i,r,m):
            saved.append([r[29]]+[m[r[1]+k] for k in (88,80,84,56)])
        self.assertEqual(twin_run(inject=inspect)[0],75)
        self.assertEqual(saved,[[77,77,81,81,46<<8]]*3)
    def test_04_duplicate_pid(self):
        self.assertEqual(twin_run(fork=77,wait=77)[0],86)
    def test_05_stale_reap(self):
        self.assertEqual(simulate(warm=True,wait=77)[0],72)
        self.assertEqual(twin_run(wait=77)[0],88)
    def test_06_wait_errors(self):
        for wait in (-1,0,82,65535):
            rc,_,out,sites=twin_run(wait=wait)
            self.assertEqual((rc,len(sites),out),(88,3,[s.NOTES750[0]]))
    def test_07_first_wait_errors(self):
        for kw,rc in ((dict(first=-1),82),(dict(reaped=81),83),(dict(initial=46<<8),84)):
            self.assertEqual(twin_run(**kw)[0],rc)
            self.assertNotIn("sleep",twin_run(**kw)[1])
    def test_08_second_status_required(self):
        for n in (None,0,47<<8,46,9,46<<8|1):
            self.assertEqual(twin_run(status=n)[0],89)
    def test_09_nonconsecutive_pids(self):
        for a,b in ((12,13),(13,12),(99999,4),(4,4+65536)):
            self.assertEqual(twin_run(first=a,reaped=a,fork=b,wait=b)[0],75)
    def damaged(self,offset,rc):
        for lap in (1,2,3):
            def flip(i,r,m):
                if i==lap:
                    if offset==29:r[29]^=1
                    else:m[r[1]+offset]^=1
            result,_,out,_=twin_run(inject=flip)
            self.assertEqual((result,out),(rc,[s.NOTES750[0]]))
    def test_10_first_pid_stack(self):self.damaged(88,86)
    def test_11_first_pid_register(self):self.damaged(29,86)
    def test_12_keyboard_fork_slot(self):self.damaged(80,88)
    def test_13_keyboard_wait_slot(self):self.damaged(84,88)
    def test_14_status_and_guard(self):
        self.damaged(56,89)
        self.damaged(60,95)
    def test_15_loop_stops_before_pid_check(self):
        self.damaged(92,91)
        for i in range(3):
            rc,_,out,sites=twin_run(wait=77,sleeps=[int(i==k) for k in range(3)])
            self.assertEqual((rc,out,len(sites)),(90,[s.NOTES750[0]],i+1))
    def test_16_relay_and_fixed_child(self):
        self.assertEqual(twin_run(first=0),(47,["fork"],[s.NOTES750[0]],[]))
        rc,calls,_,(path,argv,env)=twin_run(fork=0)
        self.assertEqual((rc,calls,path,argv),("exec",["fork","wait","fork"],b"/s750/relay",[b"/s750/relay"]))
        self.assertEqual(env,simulate(warm=True,fork=0)[3][2])
        self.assertEqual(twin_run(fork=0,exec_fail=True)[0],71)
        self.assertEqual(twin_run(fork=-1)[0],87)
    def test_18_preserve_baseline(self):
        self.assertEqual(hashlib.sha256(s.parent725()).hexdigest(),"b32242c72dc963054be9875eb3ec63ba730fb54cb7b2c8f7d7e1b797ff428ad6")
        self.assertRaises(s.Stop,s.parent625,True,True,True,False,True)
        self.assertRaises(s.Stop,s.verify_loop700,regions(s.parent725()),HISTORY,True)
        self.assertRaises(s.Stop,s.verify_loop700,regions(s.parent750()),HISTORY)
    def test_21_old_evidence_required(self):
        for pc in HISTORY:
            old=HISTORY.copy()
            old[pc]^=4
            self.assertRaises(s.Stop,s.verify_loop700,regions(s.parent750()),old,True)

HELD=["fork","wait","sleep","sleep","sleep"]
ALL=HELD+["fork","wait"]
AFTER_NOTES=list(s.NOTES775)

def after_run(fresh=77,seen=77,code=47<<8,late=None,**kw):
    return simulate(after=True,first=fresh,reaped=seen,initial=code,early=late,**kw)

class AfterLogout(unittest.TestCase):
    def test_01_order(self):
        for lo in range(16):
            self.assertEqual(after_run(low=lo),(77,ALL,AFTER_NOTES,[0x80b8]*3))
    def test_02_single_new_fork(self):
        trace=[]
        self.assertEqual(after_run(trace=trace)[0],77)
        path=[0x8094,0x80b0,0x8118]+[0x80b8,0x8124]*2+[0x80b8,0x80f0,0x8198,0x81b0,
              0x81d4,0x8200,0x8208,0x8224,0x824c,0x8108,0x81d8]
        self.assertEqual([a for a in trace if a in path],path)
    def test_03_keyboard_child_first(self):
        rc,calls,out,(path,argv,env)=after_run(fork=0)
        self.assertEqual((rc,calls,out),("exec",["fork"],AFTER_NOTES[:1]))
        self.assertEqual((path,argv),(b"/s775/relay",[b"/s775/relay"]))
        self.assertEqual(env,simulate(twin=True,fork=0)[3][2])
        self.assertEqual(after_run(fork=0,exec_fail=True)[0],71)
    def test_04_fixed_child_never_executes_shell(self):
        self.assertEqual(after_run(fresh=0),(47,HELD+["fork"],AFTER_NOTES[:2],[0x80b8]*3))
    def test_05_keyboard_pid_gate(self):
        for pid in (-1,0,77,82):
            self.assertEqual(after_run(wait=pid)[:3],(88,HELD,AFTER_NOTES[:1]))
    def test_06_keyboard_status_gate(self):
        for status in (None,0,9,46,47<<8,46<<8|1):
            self.assertEqual(after_run(status=status)[:3],(89,HELD,AFTER_NOTES[:1]))
    def test_07_bad_context(self):
        for kw in (dict(ppid=1),dict(ppid=3),dict(pid=2),dict(fail=20),dict(fail=39)):
            self.assertEqual(after_run(**kw),(87,[],[],[]))
        self.assertEqual(after_run(fork=-1)[:2],(87,["fork"]))
    def test_08_interrupted_hold(self):
        for n in range(3):
            self.assertEqual(after_run(sleeps=[int(j==n) for j in range(3)])[:3],(90,HELD[:3+n],AFTER_NOTES[:1]))
    def test_09_hold_damage(self):
        for slot,rc in ((56,89),(60,95),(80,88),(84,88),(92,91)):
            for at in (1,2,3):
                def damage(i,r,m):
                    if at==i:m[r[1]+slot]^=1
                result,calls,out,_=after_run(inject=damage)
                self.assertEqual((result,calls.count("fork"),out),(rc,1,AFTER_NOTES[:1]))
    def test_10_write_gate(self):
        for k in ("short","write_error"):
            for i,calls in enumerate(([],HELD,ALL)):
                self.assertEqual(after_run(**{k:i})[:2],(96+i,calls))
    def test_11_fresh_fork_failure(self):
        self.assertEqual(after_run(fresh=-1)[:3],(82,HELD+["fork"],AFTER_NOTES[:2]))
    def test_12_fresh_wait_mismatch(self):
        for pid in (-1,0,78,81):
            self.assertEqual(after_run(seen=pid)[:3],(83,ALL,AFTER_NOTES[:2]))
    def test_13_fresh_status_required(self):
        for n in (None,0,47,9,46<<8,47<<8|1):
            self.assertEqual(after_run(code=n)[:3],(84,ALL,AFTER_NOTES[:2]))
    def test_14_duplicate_pid(self):
        self.assertEqual(after_run(fresh=81,seen=81)[:3],(86,ALL,AFTER_NOTES[:2]))
    def test_15_saved_keyboard_pid(self):
        seen=[]
        def inspect(r,m):seen.append((r[29],m[r[1]+84],m[r[1]+80],m[r[1]+56]))
        self.assertEqual(after_run(late=inspect)[0],77)
        self.assertEqual(seen,[(81,81,77,47<<8)])
    def test_16_late_stack_changes(self):
        for slot,rc in ((60,85),(80,83),(84,86),(56,84)):
            def flip(r,m):m[r[1]+slot]^=1
            self.assertEqual(after_run(late=flip)[:3],(rc,ALL,AFTER_NOTES[:2]))
    def test_17_saved_register_damage(self):
        def flip(r,m):r[29]^=1
        self.assertEqual(after_run(late=flip)[0],86)
    def test_18_no_pid_order_assumption(self):
        for a,b in ((12,15),(99,8),(4,65540)):
            self.assertEqual(after_run(fork=a,wait=a,fresh=b,seen=b)[0],77)
    def test_19_old_routine_and_mode_guards(self):
        self.assertEqual(hashlib.sha256(s.parent750()).hexdigest(),"9ea5aac5358a464dbdd45fe48c810c666a8c8385d641a010cbedf0d974b4d3f1")
        self.assertRaises(s.Stop,s.parent625,True,True,True,True,False,True)
        self.assertRaises(s.Stop,s.verify_loop700,regions(s.parent750()),HISTORY,True,True)
    def test_20_reject_rerouted_followup(self):
        for pc in (0x8194,0x8104,0x81d4,0x8200,0x8204,0x8208,0x8224,0x824c,0x8250,0x8254,0x8108,0x8110,0x8114):
            b=bytearray(s.parent775())
            struct.pack_into(">I",b,pc-0x8094,0x60000000)
            self.assertRaises(s.Stop,s.verify_loop700,regions(b),HISTORY,True,True)

SECOND_NOTES=list(s.NOTES800)

def second_run(**kw):
    return simulate(second=True,**kw)

def check(data):
    s.verify_second800(regions(data),data)

class SecondShell(unittest.TestCase):
    def test_01_order_and_alignment(self):
        for n in range(16):
            self.assertEqual(second_run(low=n),(80,HELD+["fork","wait"],SECOND_NOTES,[0x80b8]*3))
    def test_02_keyboard_argv(self):
        rc,calls,out,(path,argv,env)=second_run(fork=0)
        self.assertEqual((rc,calls,out),("exec",["fork"],SECOND_NOTES[:1]))
        self.assertEqual((path,argv),(b"/s800/relay",[b"/s800/relay"]))
        self.assertEqual(env,simulate(after=True,fork=0)[3][2])
    def test_03_second_argv(self):
        rc,calls,out,(path,argv,env)=second_run(first=0)
        self.assertEqual((rc,calls,out),("exec",HELD+["fork"],SECOND_NOTES[:2]))
        self.assertEqual((path,argv),(b"/s800/again",[b"/s800/again"]))
        self.assertEqual(env,second_run(fork=0)[3][2])
        self.assertEqual(simulate(after=True,first=0)[0],47)
    def test_04_exec_error_no_false_exit(self):
        for kw in (dict(fork=0),dict(first=0)):
            self.assertEqual(second_run(exec_fail=True,**kw)[0],71)
        self.assertEqual(second_run(initial=71<<8)[0],84)
    def test_05_keyboard_failure_prevents_second_shell(self):
        for kw in (dict(fork=-1),dict(wait=-1),dict(status=None),dict(status=0),dict(damage=60),dict(short=1)):
            rc,calls,out,_=second_run(**kw)
            self.assertNotEqual(rc,80)
            self.assertEqual(calls.count("fork"),1)
            self.assertNotIn(SECOND_NOTES[2],out)
    def test_06_hold_precedes_exec(self):
        trace=[]
        self.assertEqual(second_run(first=0,trace=trace)[0],"exec")
        expected=[0x8094,0x80b0,0x80b8,0x80b8,0x80b8,0x8198,0x81b0,0x8208,0x8258,0x826c,0x827c]
        self.assertEqual([n for n in trace if n in expected],expected)
        for j in range(3):
            self.assertEqual(second_run(sleeps=[int(i==j) for i in range(3)])[1].count("fork"),1)
    def test_07_second_wait_requires_exact_status(self):
        for n in (None,0,9,47,46<<8,47<<8|1,81<<8):
            self.assertEqual(second_run(initial=n)[:3],(84,HELD+["fork","wait"],SECOND_NOTES[:2]))
    def test_08_distinct_children(self):
        self.assertEqual(second_run(reaped=81)[0],83)
        self.assertEqual(second_run(first=81,reaped=81)[0],86)
        self.assertEqual(second_run(first=90,reaped=90)[0],80)
    def test_09_after_wait_guard(self):
        for off,rc in ((60,85),(84,86),(80,83)):
            def flip(reg,mem):mem[reg[1]+off]^=1
            self.assertEqual(second_run(early=flip)[0],rc)
    def test_14_previous_checkpoint(self):
        self.assertEqual(hashlib.sha256(s.parent775()).hexdigest(),"c36ff88331606329d8e1d2cea1bffbffdcd18f80e4e6d7e639b56e9c8116a473")
        self.assertRaises(s.Stop,s.parent625,True,True,True,True,True,False,True)
        self.assertRaises(s.Stop,check,s.parent775())
    def test_15_corrupted_dispatch(self):
        for pc in (0x80a0,0x8214,0x8258,0x825c,0x8260,0x8264,0x8268,0x826c,0x8278,0x827c):
            data=bytearray(s.parent800())
            struct.pack_into(">I",data,pc-0x8094,0x60000000)
            self.assertRaises(s.Stop,check,data)
    def test_16_reject_swapped_paths(self):
        data=s.parent800()
        for name in (b"/s800/relay",b"/s800/again"):
            self.assertRaises(s.Stop,check,data.replace(name,b"/s800/wrong"))
        b=bytearray(data)
        b[0x825c-0x8094:0x8260-0x8094]=data[0x8268-0x8094:0x826c-0x8094]
        self.assertRaises(s.Stop,check,b)
    def test_17_invalid_vectors(self):
        for pc in (0x825c,0x8268):
            data=s.parent800()
            ptr=struct.unpack_from(">I",data,pc-0x8094)[0]&65535
            for off,val in ((0,0),(0,0xffff),(4,1)):
                b=bytearray(data)
                struct.pack_into(">I",b,ptr-0x8094+off,val)
                self.assertRaises(s.Stop,check,b)

LOGIN_NOTES=list(s.NOTES825)

def login_run(**kw):
    return simulate(login=True,**kw)

def login_check(data):
    s.verify_second800(regions(data),data,True)

class SecondLogin(unittest.TestCase):
    def test_01_complete_path(self):
        for low in range(16):
            self.assertEqual(login_run(low=low),(82,HELD+["fork","wait"],LOGIN_NOTES,[0x80b8]*3))
    def test_02_distinct_failure_code(self):
        self.assertEqual(login_run(first=-1)[:3],(92,HELD+["fork"],LOGIN_NOTES[:2]))
        self.assertEqual(simulate(second=True,first=-1)[0],82)
        self.assertEqual(login_run(initial=82<<8)[0],84)
    def test_03_first_child_path(self):
        rc,calls,out,(path,args,env)=login_run(fork=0)
        self.assertEqual((rc,calls,out,path,args),("exec",["fork"],LOGIN_NOTES[:1],b"/s825/relay",[b"/s825/relay"]))
        self.assertEqual(env,simulate(second=True,fork=0)[3][2])
    def test_04_followup_path(self):
        rc,calls,out,(path,args,env)=login_run(first=0)
        self.assertEqual((rc,calls,out),("exec",HELD+["fork"],LOGIN_NOTES[:2]))
        self.assertEqual((path,args),(b"/s825/again",[b"/s825/again"]))
        self.assertEqual(env,login_run(fork=0)[3][2])
    def test_05_no_second_shell_after_failed_hold(self):
        for kw in (dict(status=0),dict(wait=-1),dict(damage=60),dict(short=1),dict(sleeps=[0,0,1])):
            rc,calls,out,_=login_run(**kw)
            self.assertNotEqual(rc,82)
            self.assertEqual(calls.count("fork"),1)
            self.assertNotIn(LOGIN_NOTES[2],out)
    def test_06_second_wait_integrity(self):
        for kw,rc in ((dict(reaped=81),83),(dict(first=81,reaped=81),86),
                      (dict(initial=None),84),(dict(initial=46<<8),84),(dict(initial=0),84)):
            self.assertEqual(login_run(**kw)[:3],(rc,HELD+["fork","wait"],LOGIN_NOTES[:2]))
    def test_11_earlier_model_preserved(self):
        self.assertEqual(hashlib.sha256(s.parent800()).hexdigest(),"5d4c1ffa38d466594dca8c1dc9feea9748e331b606801c32e5b478c6c3d9b6ed")
        self.assertRaises(s.Stop,s.parent625,True,True,True,True,True,True,False,True)
        self.assertRaises(s.Stop,login_check,s.parent800())
        self.assertRaises(s.Stop,s.verify_second800,regions(s.parent825()),s.parent825())
    def test_12_reject_corrupt_exit_routes(self):
        b=s.parent825()
        for pc in (0x8210,0x81fc):
            w=s.instruction(regions(b),pc)
            dest=s.destination520(pc,w,0) if pc==0x81fc else pc+((w&65535)^32768)-32768
            for at in (pc,dest):
                data=bytearray(b)
                struct.pack_into(">I",data,at-0x8094,0x60000000)
                self.assertRaises(s.Stop,login_check,data)
    def test_13_reject_stale_or_swapped_relays(self):
        b=s.parent825()
        for src,dst in ((b"/s825/again",b"/s800/again"),(b"/s825/relay",b"/s825/again")):
            self.assertRaises(s.Stop,login_check,b.replace(src,dst))

KEYS_NOTES=list(s.NOTES850)

def keys_run(**kw):
    return simulate(login=850,**kw)

def keys_verify(data):
    s.verify_loop700(regions(data),HISTORY,True,True,850)
    s.verify_second800(regions(data),data,850)

class TwoKeys(unittest.TestCase):
    def test_01_success(self):
        for n in range(16):
            self.assertEqual(keys_run(low=n),(85,HELD+["fork","wait"],KEYS_NOTES,[0x80b8]*3))
    def test_02_guard_distinct_from_success(self):
        def damage(r,m):m[r[1]+60]^=1
        self.assertEqual(simulate(login=True,early=damage)[0],85)
        self.assertEqual(keys_run(early=damage)[0],93)
        self.assertEqual(keys_run(first=-1)[0],92)
        self.assertEqual(keys_run(initial=85<<8)[0],84)
    def test_03_pid_integrity(self):
        for kw,rc in ((dict(wait=77),88),(dict(first=81,reaped=81),86),(dict(reaped=81),83)):
            self.assertEqual(keys_run(**kw)[0],rc)
    def test_04_separate_dispatch(self):
        for opts,folder,calls in ((dict(fork=0),b"/s850/relay",["fork"]),(dict(first=0),b"/s850/again",HELD+["fork"])):
            rc,seen,out,(path,args,env)=keys_run(**opts)
            self.assertEqual((rc,seen,path,args),("exec",calls,folder,[folder]))
            self.assertEqual(keys_run(exec_fail=True,**opts)[0],71)
    def test_05_hold_gate(self):
        for n in range(3):
            self.assertEqual(keys_run(sleeps=[int(n==j) for j in range(3)])[:3],(90,HELD[:3+n],KEYS_NOTES[:1]))
    def test_09_prior_image(self):
        self.assertEqual(hashlib.sha256(s.parent825()).hexdigest(),"ab34d891822a4fc80021d9d1525737f1c704c79c63d62fb5c6aea7902d17cf9b")
        self.assertRaises(s.Stop,keys_verify,s.parent825())
        self.assertRaises(s.Stop,s.parent625,login=850)
    def test_10_reject_stale_return_codes(self):
        data=s.parent850()
        keys_verify(data)
        success=s.destination520(0x81fc,s.instruction(regions(data),0x81fc),0)
        guard=0x8248+((s.instruction(regions(data),0x8248)&65535)^32768)-32768
        for pc,rc in ((guard,85),(success,82)):
            b=bytearray(data)
            struct.pack_into(">I",b,pc-0x8094,0x38600000+rc)
            self.assertRaises(s.Stop,keys_verify,b)
