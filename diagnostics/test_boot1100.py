"""Emulate 11.0.0 with controlled wait, open, write and sleep results."""
import struct
import unittest
import boot1100 as p


def model(kid=3,wait=3,status=46<<8,sleeps=(0,0,0,0,0),fd=5,open_error=False,events=None,fail=-1,short=-1,damage=0):
    data=p.fixture()
    pc=0x80ac
    r=[0]*32
    r[1]=0x100000
    r[3]=kid
    mem={}
    cmp=None
    messages=[]
    observed=[]
    for tick in range(550):
        if pc==0x811c:
            # Validate the three original instructions at the hold entry.
            assert data[0x711c:0x7128]==p.words(0x38600001,0x48001941,0x4bfffff8)
            return messages,observed
        w=struct.unpack_from(">I",data,pc-4096)[0]
        op=w>>26
        a=(w>>16)&31
        d=(w>>21)&31
        imm=((w&65535)^32768)-32768
        nxt=pc+4
        if op==37:
            assert d==a==1 and imm==-128
            r[1]+=imm
        elif op==14:r[d]=(r[a] if a else 0)+imm
        elif op==15:
            assert a==0
            r[d]=imm<<16
        elif op==24:r[a]=r[d]|(w&65535)
        elif op==36:mem[r[a]+imm]=r[d]
        elif op==38:mem[r[a]+imm]=r[d]&255
        elif op==32:r[d]=mem[r[a]+imm]
        elif op==11:cmp=r[a]-imm
        elif op==31 and w&2047==0:cmp=r[a]-r[(w>>11)&31]
        elif op==21:
            shift=(w>>11)&31
            left=(w>>6)&31
            right=(w>>1)&31
            assert right==31 and not w&1
            v=r[d]&0xffffffff
            r[a]=((v<<shift)|(v>>(32-shift)))&(0xffffffff>>left)
        elif op==16:
            assert d in (4,12) and a in (0,2) and cmp is not None
            if (cmp<0 if a==0 else cmp==0)==(d==12):nxt=pc+imm
        elif op==18:
            assert w&2==0
            dst=pc+((w&0x3fffffc)^0x2000000)-0x2000000
            if not w&1:nxt=dst
            else:
                assert r[1]==0x100000-128
                if dst==0x9c50:
                    assert pc==0x80b0 and not observed
                    assert r[3:6]==[kid,r[1]+56,0] and mem[r[4]]==-1
                    if status is not None:mem[r[4]]=status
                    value=wait
                    observed.append("wait")
                else:
                    assert dst==0x9a60 and r[3]==1 and observed[0]=="wait"
                    assert messages==[b"S1102 0x%08x\n"%kid]+[bytes([k]) for k in b"K12345"[:len(observed)]]
                    value=sleeps[len(observed)-1]
                    observed.append("sleep")
                    if damage==30:r[30]+=1
                    elif damage:mem[r[1]+damage]^=1
                r[3:13]=[value]+[None]*9
                cmp=None
        elif w==0x44000002:
            if r[0]==5:
                assert observed==['wait'] and not messages
                assert data[r[3]-4096:r[3]-4096+13]==b'/dev/console\0'
                assert r[4:6]==[0x20001,0]
                if events is not None:events.append(('open',r[4]))
                r[3:13]=[5 if open_error else fd]+[None]*9
                pc=nxt if open_error else nxt+4
                continue
            assert r[0]==4 and r[3]==(1 if open_error or fd<3 or not observed else fd)
            if events is not None:events.append(('write',r[3]))
            dest=r[4]
            n=r[5]
            if dest==r[1]+96:
                assert n==17
                msg=struct.pack(">II",mem[dest],mem[dest+4])+bytes(mem[dest+j] for j in range(8,17))
            else:
                assert 4096<dest<4096+len(data)-n
                msg=data[dest-4096:dest-4096+n]
            index=len(messages)
            if index!=fail:nxt+=4
            sent=0 if index==fail else n-int(index==short)
            messages.append(msg[:sent])
            r[3:13]=[sent]+[None]*9
            cmp=None
        else:raise AssertionError((hex(pc),hex(w)))
        pc=nxt
    raise AssertionError("failed to reach hold")

class ScalarBoot(unittest.TestCase):
    def test_01_success(self):
        self.assertEqual(model(),([b"S1102 0x00000003\n",b"K",b"1",b"2",b"3",b"4",b"5",b" HOLD\n"],["wait"]+["sleep"]*5))
    def test_02_fresh_fd(self):
        for fd in [3,4,7,32,256]:
            events=[]
            out,calls=model(fd=fd,events=events)
            self.assertEqual(events,[('open',0x20001)]+[('write',fd)]*8)
            self.assertEqual(len(calls),6)
    def test_03_no_child(self):
        for n in [0,-1]:
            self.assertEqual(model(kid=n),([b' STOP\n'],[]))
    def test_04_wait_error(self):
        self.assertEqual(model(wait=-1),([b'S1102 0xffffffff\n',b' STOP\n'],['wait']))
    def test_05_wait_mismatch(self):
        for n in [0,1,2,4,0x78ab]:
            out,calls=model(wait=n)
            self.assertEqual(out[0],b'S1102 0x%08x\n'%n)
            self.assertIn(b'STOP',out[-1])
            self.assertEqual(calls,['wait'])
    def test_06_bad_status(self):
        for n in [0,4,46,0x2e01,0x2f00,0x5100,0xffff,None]:
            out,calls=model(status=n)
            self.assertIn(b'STOP',out[-1])
            self.assertEqual(calls,['wait'])
    def test_07_open_fail(self):
        events=[]
        self.assertEqual(model(open_error=True,events=events),([b' OPEN FAIL\n'],['wait']))
        self.assertEqual(events[-1],('write',1))
    def test_08_short_write(self):
        for kw in [dict(fail=0),dict(short=0)]:
            out,calls=model(**kw)
            self.assertIn(b'STOP',out[-1])
            self.assertEqual(calls,['wait'])
    def test_09_final_write(self):
        for kw in [dict(fail=7),dict(short=7)]:
            out,calls=model(**kw)
            self.assertFalse(out[-1].endswith(b'HOLD\n'))
            self.assertEqual(len(calls),6)
    def test_10_sleep_error(self):
        for i in range(5):
            out,calls=model(sleeps=[int(j==i) for j in range(5)])
            self.assertIn(b'STOP',out[-1])
            self.assertEqual(len(calls),2+i)
    def test_11_guards(self):
        for d in (30,56,60,80,84,92):self.assertIn(b'STOP',model(damage=d)[0][-1])
    def test_26_refuse_stdio_as_spare(self):
        for n in [0,1,2]:
            self.assertEqual(model(fd=n),([b' OPEN FAIL\n'],['wait']))
    def test_27_larger_pids(self):
        for pid in (12,0x1234567,0x789abcde,0xfedcba,0x7fffffff):
            self.assertEqual(model(kid=pid,wait=pid)[0][0],b'S1102 0x%08x\n'%pid)
    def test_28_no_old_markers(self):
        for item in [b'S900>',b'S901 fork',b'S902 rc46',b'S903 sleep']:
            self.assertNotIn(item,p.trace1100(0x1740,0x38a00000)[0])
    def test_30_small_gap(self):
        self.assertLessEqual(len(p.trace1100(0x1740,0x38a00000)[0]),524)
        self.assertRaises(p.Stop,p.trace1100,0x8000,0x38a00000)
    def test_31_failed_fallback(self):
        self.assertEqual(model(open_error=True,fail=0),([b''],['wait']))
    def test_33_wait_only_before_open(self):
        events=[]
        model(status=0,events=events)
        self.assertEqual(events,[('open',0x20001),('write',5),('write',5)])

    def test_16_early_failure(self):
        for kw in [dict(wait=-1),dict(wait=4),dict(status=4),dict(status=None)]:
            out,calls=model(**kw)
            self.assertNotIn(b'K',out)
            self.assertEqual(calls,['wait'])
    def test_17_status_visible(self):
        for i in range(5):
            out,calls=model(sleeps=tuple(int(n==i) for n in range(5)))
            self.assertEqual(b''.join(out[1:-1]),b'K12345'[:i+1])
            self.assertEqual(out[-1],b' STOP\n')
    def test_18_bad_progress_write(self):
        for i in range(1,7):
            out,calls=model(fail=i)
            self.assertEqual(len(calls),i)
            self.assertEqual(out[-1],b' STOP\n')
    def test_19_short_progress(self):
        for i in range(1,7):
            out,calls=model(short=i)
            self.assertEqual(out[i],b'')
            self.assertEqual(out[-1],b' STOP\n')
    def test_20_final_recheck(self):
        for i in (56,60,80,84):
            out,calls=model(damage=i,sleeps=(0,0,0,0,0))
            self.assertNotIn(b' HOLD\n',out)
    def test_21_new_descriptor(self):
        events=[]
        model(fd=62,events=events)
        self.assertEqual(events[1:],[('write',62)]*8)
    def test_23_boot_trace(self):
        data,pc=p.trace1100(0x1740,0x38a00000)
        self.assertEqual((len(data),pc),(498,0x1774))
        self.assertEqual(b''.join(model()[0]),b'S1102 0x00000003\nK12345 HOLD\n')
    def test_25_held_without_completion(self):
        out,calls=model(fail=7)
        self.assertEqual(b''.join(out[1:]),b'K12345')
        self.assertEqual(calls.count("sleep"),5)
