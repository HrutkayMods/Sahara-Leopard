"""Exercise the generated PowerPC bytes with two simulated Darwin tasks.
Trap results, scheduling, bootstrap inheritance and Mach translation are models.
"""
import struct, unittest, copy
import hashlib
import build_cross as p
U=lambda x:x&0xffffffff
S=lambda x:U(x) if U(x)<0x80000000 else U(x)-0x100000000
image=p.gen()[0]
def task(pid):
    regs=[0]*32
    regs[1]=0x100000
    return dict(pid=pid, reg=regs, memory={}, pc=0, cc=0, ports=[], status=None)

def execute(state):
    reg=state["reg"]; memory=state["memory"]; pc=state["pc"]; cc=state["cc"]
    words=struct.unpack_from(">1024I",image,p.ENTRY)
    def read(a,n):
        if p.BASE<=a<p.BASE+len(image): return image[a-p.BASE:a-p.BASE+n]
        return bytes(memory.get(a+i,0) for i in range(n))
    def write(a,b):
        assert 0xff800 <= a and a+len(b)<=0x100000
        for i,x in enumerate(b): memory[a+i]=x
    def rd(a):return int.from_bytes(read(a,4),"big")
    def w(a,v):write(a,p.pack(U(v)))
    for _ in range(500):
        assert 0<=pc<len(words)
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
            state.update(pc=pc+2,cc=cc)
            return S(reg[0]),read,write
        else: raise AssertionError(hex(instr))
        pc+=1
    raise AssertionError("no trap")

def simulate(fault='',pid=2,child=97):
    par=task(pid); tasks=[par]; output=bytearray()
    req=None; reply=None; sent=False; polls=0; inherited=False
    timeout=0x10004003
    for step in range(1500):
        for t in tasks[:]:
            if t['status'] is not None:continue
            saved=t['pc'],t['reg'][:],t['cc']
            n,read,write=execute(t)
            r=t['reg']; parent=t is par
            def error(code):
                r[3]=code
                t['pc']-=1
            def defer():
                t['pc'],t['reg'],t['cc']=saved
            if n==20:r[3]=t['pid']
            elif n==39:r[3]=(9 if fault=='ppid' else 1) if parent else pid
            elif n==4:
                assert r[3]==1
                output.extend(read(r[4],r[5])); r[3]=r[5]
            elif n==-26:
                name=(200 if parent else 500)+len(t['ports'])+1
                t['ports'].append(name)
                r[3]=0 if fault=='ports' else name
            elif n==-28:r[3]=310 if parent else 801
            elif n==2:
                assert parent and inherited and len(tasks)==1
                if fault=='fork':error(35); continue
                c=copy.deepcopy(t); c.update(pid=child,ports=[])
                c['reg'][3:5]=[pid,1]; r[3:5]=[child,0]; tasks.append(c)
            elif n==7:
                assert parent and r[3:7]==[child,0xff810,1,0]
                polls+=1
                if fault=='eintr' and polls==1:error(4); continue
                if fault=='wait':error(10); continue
                status=tasks[1]['status']
                if status is None or fault=='stuck':r[3]=0
                else:
                    r[3]=child
                    write(r[4],p.pack(4 if fault=='signal' else status<<8))
            elif n==1:t['status']=r[3]
            elif n==-31:
                ptr,opt,size,cap,port,ms,notify=r[3:10]
                assert ptr==0xff840 and notify==0 and 0<ms<=6000
                assert opt==((17 if size else 0)|(258 if port else 0))
                assert cap==(1024 if port else 0)
                def deliver(seq,group):
                    data=list(seq)
                    if fault.startswith(group+':'):
                        data[int(fault.split(':')[1])]^=1
                    write(ptr,p.pack(*data))
                r[3]=0
                if size:
                    m=struct.unpack('>%dI'%(size//4),read(ptr,size))
                    if size==52:
                        assert parent and port==202 and m==(0x80001513,52,310,202,0,3410,1,201,0,0x1400,0,0,4)
                        if fault=='setrpc':r[3]=timeout;continue
                        inherited=fault!='seterr'
                        deliver([0x1200,36,0,202,0,3510,0,0,0 if inherited else 5],'set')
                    elif size==36:
                        assert not parent and port==501 and inherited
                        assert m==(0x1513,36,801,501,0,3409,0,0,4)
                        if fault=='getrpc':r[3]=timeout;continue
                        if fault=='geterr':deliver([0x1200,36,0,501,0,3509,0,0,5],'get')
                        else:deliver([0x1200 if fault=='simple' else 0x80001200,40,0,501,0,3509,1,
                                      0 if fault=='null' else 811,0,0x1200 if fault=='type' else 0x1100],'get')
                    elif not parent:
                        assert not port and m==(0x1513,32,811,502,0,0x5326,child,pid)
                        if fault=='send':r[3]=0x10000004;continue
                        req=[0x1112,32,0 if fault=='noport' else 920,201,0,*m[5:]]
                    else:
                        assert not port and m==(18,32,920,0,0,0x538a,pid,child)
                        if fault=='replysend':r[3]=0x10000004;continue
                        reply=[0x1200,32,0,502,0,*m[5:]]
                        sent=True
                elif ms==25:
                    assert port==(201 if parent else 502)
                    r[3]=0 if fault==('extra_req' if parent else 'extra_reply') else timeout
                elif ms==50:
                    assert parent and port==202
                    r[3]=timeout
                elif parent:
                    assert port==201 and ms==6000
                    if req:deliver(req,'req');req=None
                    elif tasks[1]['status'] is not None:r[3]=timeout
                    else:defer()
                else:
                    assert port==502 and ms==5000
                    if reply and fault!='lost':deliver(reply,'rep');reply=None
                    elif polls or sent:r[3]=timeout
                    else:defer()
            else:raise AssertionError(n)
        if all(t['status'] is not None for t in tasks):
            return output.decode(),[t['status'] for t in tasks],polls
    raise AssertionError('did not finish')

class Tests(unittest.TestCase):
    def test_image(self):
        self.assertEqual(hashlib.sha256(image).hexdigest(),
                         '70817dc50dc213e1989cc437fdf0f712031107691bd151769eb192e36f08a25c')
        self.assertEqual(len(image),8192)
        self.assertEqual(struct.unpack_from('>7I',image),(0xfeedface,18,0,2,3,424,1))
        self.assertEqual(struct.unpack_from('>5I',image,28+56+192),(5,176,1,40,0x1200))
    def test_pass(self):
        for case in ('','eintr'):
            for child in (3,97,54321):
                out,exits,polls=simulate(case,child=child)
                self.assertEqual(exits,[0,0])
                self.assertIn('reaped child PID 0x%08x'%child,out)
                self.assertIn('0.32 PASS',out)
                self.assertNotIn('FAIL',out)
    def test_pid(self):
        for pid in (1,3,909):
            out,exits,_=simulate(pid=pid)
            self.assertEqual(exits,[1])
            self.assertNotIn('PASS',out)
    def test_errors(self):
        cases='ppid ports fork setrpc seterr getrpc geterr simple null type send replysend lost extra_req extra_reply stuck signal noport wait'.split()
        for group,idx in [('set',[1,3,5,8]),('get',[1,3,5,6,9]),('req',[0,1,3,5,6,7]),('rep',[0,1,2,3,5,6,7])]:
            cases.extend('%s:%d'%(group,i) for i in idx)
        for case in cases:
            with self.subTest(case=case):
                out,exits,polls=simulate(case)
                self.assertEqual(exits[0],1)
                self.assertIn('FAIL',out)
                self.assertNotIn('PASS',out)
                if case=='stuck':self.assertEqual(polls,160)
if __name__=='__main__':unittest.main()
