"""Instruction-subset simulation; not native Mach/PPC validation."""
import unittest, struct
import build_shellprobe as p
U=lambda x:x&0xffffffff
S=lambda x:U(x) if U(x)<0x80000000 else U(x)-0x100000000
def simulate(selftest=False, child=False, setup_error=0, outcome="pass", pid=100,
             faultpc=0x8fedcba0, exec_errno=0, fork_error=0, variant="control", interactive=True, console_errno=0, dup_errno=0):
    image,words,recs,labels=p.gen(selftest,variant,interactive); reg=[0]*32; reg[1]=0x100000
    memory={}; pc=0; cc=0; trace=[]; afterfork=False; ports=0; replied=False; polls=0
    killed=False
    def read(a,n):
        if p.BASE<=a<p.BASE+len(image): return image[a-p.BASE:a-p.BASE+n]
        return bytes(memory.get(a+i,0) for i in range(n))
    def write(a,b):
        assert a>=0x0f0000
        for i,x in enumerate(b): memory[a+i]=x
    def rd(a):return int.from_bytes(read(a,4),"big")
    def w(a,v):write(a,p.pack(U(v)))
    def cstr(a):return image[a-p.BASE:].split(b"\0",1)[0]
    def ret():
        return b"".join(x[1] for x in trace if x[0]=="write"),trace
    for _ in range(15000):
        instr=words[pc]; op=instr>>26; t=(instr>>21)&31; a=(instr>>16)&31; b=(instr>>11)&31
        imm=instr&65535; si=imm if imm<32768 else imm-65536
        if op==14:reg[t]=U((reg[a] if a else 0)+si)
        elif op==15:reg[t]=U((reg[a] if a else 0)+(si<<16))
        elif op==24:reg[a]=U(reg[t]|imm)
        elif op==7:reg[t]=U(reg[a]*si)
        elif op==11:
            x=S(reg[a]);cc=(x>si)-(x<si)
        elif op==31:
            if instr&0xfc0007ff==0x7c000214:reg[t]=U(reg[a]+reg[b])
            else:
                assert instr&0xfc0007ff==0x7c000000
                x,y=S(reg[a]),S(reg[b]);cc=(x>y)-(x<y)
        elif op==36:w(reg[a]+si,reg[t])
        elif op==32:reg[t]=rd(reg[a]+si)
        elif op==34:reg[t]=read(reg[a]+si,1)[0]
        elif op==16:
            bo=(instr>>21)&31; bi=(instr>>16)&31
            flag=(bi==2 and cc==0) or (bi==1 and cc==1) or (bi==0 and cc==-1)
            take=flag if bo==12 else not flag if bo==4 else None
            assert take is not None
            if take:
                d=instr&0xfffc;pc+=(d if d<32768 else d-65536)//4;continue
        elif op==18:
            d=instr&0x03fffffc;pc+=(d if d<1<<25 else d-(1<<26))//4;continue
        elif instr==0x44000002:
            n=S(reg[0]);err=None
            if n==20:reg[3]=pid+1 if child and afterfork else pid
            elif n==5:
                assert cstr(reg[3])==b"/dev/console" and reg[4:6]==[2,0]
                trace.append(("open",reg[4]))
                if console_errno:err=console_errno
                else:reg[3]=7
            elif n==90:
                assert reg[3]==7 and reg[4] in (0,1,2)
                trace.append(("dup2",reg[3],reg[4]))
                if dup_errno:err=dup_errno
                else:reg[3]=reg[4]
            elif n==6:
                assert reg[3]==7
                trace.append(("close",reg[3]));reg[3]=0
            elif n==4:
                assert reg[3]==1;trace.append(("write",read(reg[4],reg[5])));reg[3]=reg[5]
            elif n==-26:
                ports+=1;reg[3]=200+ports
            elif n==-28:reg[3]=300
            elif n==-31:
                msg,opt,send,recv,port,timeout,notify=reg[3:10];assert notify==0
                if send==60:
                    assert (opt,recv,port,timeout)==(275,1024,202,2000)
                    expected=(0x80001513,60,300,202,0,3413,1,201,0,0x1400,0,0,4,2,1)
                    assert struct.unpack(">15I",read(msg,60))==expected
                    write(msg,p.pack(0,36,0,202,0,3513,0,0,setup_error));reg[3]=0
                elif send==0:
                    assert (opt,recv,port,timeout)==(258,1024,201,1000)
                    if outcome in ("fault","malformed","replyfail") and not replied:
                        code=[1,2]; state=[faultpc,0x0000f032]+[0]*34+[0x12345678,0,0,0]
                        assert len(state)==40
                        count=40 if outcome!="malformed" else 39
                        words_in=(0x12,216,401,201,0,2402,0,0,2,2,*code,1,count,*state)
                        assert len(words_in)*4==216
                        write(msg,p.pack(*words_in));reg[3]=0
                    else:reg[3]=0x10004003
                elif send==36:
                    assert (opt,recv,port,timeout)==(17,0,0,1000)
                    assert struct.unpack(">9I",read(msg,36))==(18,36,401,0,0,2502,0,0,5)
                    replied=True;reg[3]=0 if outcome!="replyfail" else 0x10000004
                else:raise AssertionError(send)
            elif n==2:
                if fork_error:err=fork_error
                else:afterfork=True;reg[3]=pid+1
            elif n==59:
                args=[];ap=reg[4]
                while rd(ap):args.append(cstr(rd(ap)));ap+=4
                env=[]; ep=reg[5]
                while rd(ep):env.append(cstr(rd(ep)));ep+=4
                trace.append(("exec",cstr(reg[3]),args,env))
                if exec_errno:err=exec_errno
                else:return (*ret(),("exec",))
            elif n==7:
                assert reg[3]==pid+1 and reg[5]==1 and reg[6]==0
                polls+=1
                status=9 if killed else 4 if replied else 0 if (outcome=="pass" and polls>1) or (outcome=="slowpass" and polls>45) else 4 if outcome=="uncaught" and polls>1 else None
                if status is None:reg[3]=0
                else:w(reg[4],status);reg[3]=pid+1
            elif n==37:
                assert reg[3]==pid+1 and reg[4]==9
                killed=True;reg[3]=0
            elif n==1:return (*ret(),("exit",reg[3]))
            elif n==93:
                assert reg[3:8]==[0]*5
                return (*ret(),("stay",))
            else:raise AssertionError(n)
            if err is not None:reg[3]=err;pc+=1;continue
            pc+=2;continue
        else:raise AssertionError(hex(instr))
        pc+=1
    raise AssertionError("did not finish")
class Tests(unittest.TestCase):
    def test_success(self):
        o,t,r=simulate();self.assertEqual(r,("exit",0));self.assertIn(b"Raw wait status: 0x00000000",o)
    def test_fault(self):
        o,t,r=simulate(outcome="fault",pid=1);self.assertEqual(r,("stay",));self.assertIn(b"Fault PC (SRR0): 0x8fedcba0",o);self.assertIn(b"LR: 0x12345678",o);self.assertIn(b"Raw wait status: 0x00000004",o)
    def test_selftest(self):
        o,t,r=simulate(selftest=True,outcome="fault",faultpc=0x1200);self.assertEqual(r,("exit",0));self.assertIn(b"Expected self-test PC: 0x00001200",o)
    def test_selftest_wrong_pc(self):
        o,t,r=simulate(selftest=True,outcome="fault",faultpc=0x1204);self.assertEqual(r,("exit",1))
    def test_setup_error(self):
        o,t,r=simulate(setup_error=4);self.assertEqual(r,("exit",1));self.assertIn(b"Exception setup error: 0x00000004",o)
    def test_uncaught(self):
        o,t,r=simulate(outcome="uncaught");self.assertEqual(r,("exit",1));self.assertIn(b"No exception message captured",o)
    def test_malformed(self):
        o,t,r=simulate(outcome="malformed");self.assertEqual(r,("exit",1));self.assertIn(b"Unexpected exception message",o)
    def test_timeout(self):
        o,t,r=simulate(outcome="timeout",interactive=False);self.assertEqual(r,("exit",1));self.assertIn(b"Child timed out",o)
    def test_reply_error(self):
        o,t,r=simulate(outcome="replyfail");self.assertEqual(r,("exit",1));self.assertIn(b"Mach reply error: 0x10000004",o)
    def test_child(self):
        o,t,r=simulate(child=True);self.assertEqual(r,("exec",));self.assertEqual(t[-1][1:3],(b"/bin/bash",[b"/bin/bash",b"--noprofile",b"--norc",b"--noediting",b"-i"]))
    def test_control_environment(self):
        o,t,r=simulate(child=True)
        self.assertEqual(t[-1][3],[b"DYLD_PRINT_LIBRARIES=1",b"DYLD_PRINT_INITIALIZERS=1",b"DYLD_LIBRARY_PATH=/SaharaCompat07/control",b"DYLD_SHARED_REGION=avoid",b"DYLD_NO_FIX_PREBINDING=1",b"DYLD_PRINT_SEGMENTS=1",b"TERM=dumb",b"PS1=SaharaG4# ",b"PATH=/bin:/sbin:/usr/bin:/usr/sbin",b"HOME=/var/root",b"HISTFILE=/dev/null",b"HISTSIZE=0",b"LC_ALL=C"])
    def test_patched_environment(self):
        o,t,r=simulate(child=True,variant="patched")
        self.assertIn(b"DYLD_LIBRARY_PATH=/SaharaCompat07/patched",t[-1][3])
        self.assertNotIn(b"DYLD_LIBRARY_PATH=/SaharaCompat07/control",t[-1][3]);self.assertIn(b"PS1=SaharaG3# ",t[-1][3])
        self.assertIn(b"DYLD_SHARED_REGION=avoid",t[-1][3])
    def test_selftest_child(self):
        o,t,r=simulate(selftest=True,child=True);self.assertEqual(r,("exec",));self.assertEqual(t[-1][1:3],(b"./faulttarget",[b"./faulttarget"]))
    def test_exec_error(self):
        o,t,r=simulate(child=True,exec_errno=86);self.assertEqual(r,("exit",100));self.assertIn(b"execve errno: 0x00000056",o)
    def test_fork_error(self):
        o,t,r=simulate(fork_error=35);self.assertEqual(r,("exit",1));self.assertIn(b"fork errno: 0x00000023",o)
    def test_pid1_console(self):
        o,t,r=simulate(pid=1,child=True)
        self.assertEqual(r,("exec",))
        self.assertEqual([x for x in t if x[0] in ("open","dup2","close")],[("open",2),("dup2",7,0),("dup2",7,1),("dup2",7,2),("close",7)])
        self.assertIn(b"console read/write attached",o)
    def test_console_open_failure(self):
        o,t,r=simulate(pid=1,console_errno=6)
        self.assertEqual(r,("stay",));self.assertIn(b"Console open/dup2 errno: 0x00000006",o)
        self.assertNotIn(b"Exception port setup OK",o)
    def test_console_dup_failure(self):
        o,t,r=simulate(pid=1,dup_errno=9)
        self.assertEqual(r,("stay",));self.assertIn(b"Console open/dup2 errno: 0x00000009",o)
        self.assertNotIn(b"Exception port setup OK",o)
    def test_interactive_wait(self):
        o,t,r=simulate(outcome="slowpass",pid=1)
        self.assertEqual(r,("stay",));self.assertIn(b"Raw wait status: 0x00000000",o)
        self.assertNotIn(b"timed out",o)
    def test_macho(self):
        for test in (False,True):
            image,w,_,_=p.gen(test);self.assertEqual(len(image),8192)
            self.assertEqual(struct.unpack_from(">7I",image)[:5],(0xfeedface,18,0,2,3))
            self.assertEqual(struct.unpack_from(">%dI"%len(w),image,p.ENTRY),tuple(w))
if __name__=="__main__":unittest.main()
