"""Run python3 -B -m unittest test_boot1200 from diagnostics."""
import struct
import unittest
import boot1200 as p

def model(kid=3, wait=3, status=0, fd=5, open_error=False, events=None, fail=-1,
          short=-1, damage=0, start=0x1740, q=4, timer=0, watch=0, closed=0):
    lr=None
    data=p.fixture(start)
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
        elif w==0x4e800020:
            assert lr is not None
            nxt,lr=lr,None
        elif op==18:
            assert w&2==0
            dst=pc+((w&0x3fffffc)^0x2000000)-0x2000000
            if not w&1:nxt=dst
            elif 4096<=dst<0x3000:
                assert lr is None
                lr,nxt=nxt,dst
            else:
                assert r[1]==0x100000-128
                if dst==0x9c50:
                    assert pc==0x80b0 and not observed
                    assert r[3:6]==[kid,r[1]+56,0] and mem[r[4]]==-1
                    if status is not None:mem[r[4]]=status
                    value=wait
                    observed.append("wait")
                elif dst==0x9710:
                    assert observed==["wait"]
                    value=q
                    observed.append("queue")
                elif dst==0x9700:
                    assert r[3:9]==[q,r[1]+80,1,0,0,0]
                    values=[mem[r[1]+i]&0xffffffff for i in range(80,100,4)]
                    rec=struct.unpack(">IhHIiI",struct.pack(">5I",*values))
                    if observed==["wait","queue"]:
                        assert rec==(0,-7,17,1,60,0)
                        observed.append("timer")
                        value=timer
                    else:
                        assert observed==["wait","queue","timer"] and timer==0
                        assert rec==(15,-6,1,0,0,0)
                        observed.append("watch")
                        value=watch
                    for i in range(80,100,4):mem[r[1]+i]=0xdeadbeef
                else:
                    assert dst==0x9600 and r[3]==q and q>=0 and q!=fd and "close" not in observed
                    observed.append("close")
                    value=closed
                    if damage:mem[r[1]+damage]^=1
                r[0]=None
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

OK=[b'Q',b'T',b'S',b' CLOSED HOLD\n']
STOP=b' STOP\n'
ALL=['wait','queue','timer','watch','close']

class QueueTrial(unittest.TestCase):
    def test_01_success(self):
        self.assertEqual(model(),(OK,ALL))
    def test_02_dynamic_ids(self):
        for pid in (1,3,65535,100001):
            self.assertEqual(model(kid=pid,wait=pid),(OK,ALL))
    def test_03_status(self):
        for n in range(1,256):
            self.assertEqual(model(status=n<<8),([STOP],['wait']))
    def test_04_signal_or_unset(self):
        for n in (None,-1,4,9,15,127,65535):
            self.assertEqual(model(status=n),([STOP],['wait']))
    def test_05_no_child(self):
        for kid in (-1,0):
            self.assertEqual(model(kid=kid),([STOP],[]))
    def test_06_wait_error(self):
        for pid in (-1,0,1,4):
            self.assertEqual(model(wait=pid),([STOP],['wait']))
    def test_07_console_failure(self):
        self.assertEqual(model(open_error=True),([STOP],['wait']))
    def test_08_low_console(self):
        for fd in range(3):self.assertEqual(model(fd=fd),([STOP],['wait']))
    def test_09_negative_queue(self):
        self.assertEqual(model(q=-1),([STOP],ALL[:2]))
    def test_10_low_queue(self):
        for q in range(3):self.assertEqual(model(q=q),([STOP],ALL[:2]+['close']))
    def test_11_alias(self):
        self.assertEqual(model(q=5),([STOP],ALL[:2]))
    def test_12_timer_fail(self):
        for rc in (-1,1):self.assertEqual(model(timer=rc),([b'Q',STOP],ALL[:3]+['close']))
    def test_13_watch_fail(self):
        for rc in (-1,1):self.assertEqual(model(watch=rc),([b'Q',b'T',STOP],ALL))
    def test_14_close_fail(self):
        for rc in (-1,1):self.assertEqual(model(closed=rc),(OK[:3]+[STOP],ALL))
    def test_15_error_cleanup(self):
        self.assertEqual(model(timer=-1,closed=-1),([b'Q',STOP],ALL[:3]+['close']))
    def test_16_write_failure(self):
        for index in range(3):
            self.assertEqual(model(fail=index),(OK[:index]+[b'',STOP],ALL[:index+2]+['close']))
    def test_17_short_progress(self):
        for index in range(3):
            self.assertEqual(model(short=index),(OK[:index]+[b'',STOP],ALL[:index+2]+['close']))
    def test_18_final_write(self):
        self.assertEqual(model(fail=3),(OK[:3]+[b''],ALL))
        self.assertEqual(model(short=3),(OK[:3]+[OK[3][:-1]],ALL))
    def test_19_guard(self):
        for off in (56,60,64,68):self.assertEqual(model(damage=off),(OK[:3]+[STOP],ALL))
    def test_20_descriptor(self):
        for q in (3,19,107,511):
            events=[]
            self.assertEqual(model(fd=6,q=q,events=events),(OK,ALL))
            self.assertEqual(events,[('open',0x20001)]+[('write',6)]*4)
    def test_21_layout(self):
        trace,resume=p.queue1200(0x1740,0x38a00000,0x9600)
        self.assertEqual((len(trace),resume),(491,0x1774))
    def test_22_move(self):
        for start in [0x1100,0x1400,0x1e00]:
            self.assertEqual(model(start=start),(OK,ALL))
    def test_23_invalid_start(self):
        for start in [0xff0,0x1741,0x1e10]:
            self.assertRaises(p.Stop,p.fixture,start)
    def test_24_invalid_setup(self):
        for w in [0x44000002,0x48000001,0x4e800020]:
            self.assertRaises(p.Stop,p.queue1200,0x1740,w,0x9600)
    def test_25_invalid_close(self):
        for address in [0x9601,0x3000000]:
            self.assertRaises(p.Stop,p.queue1200,0x1740,0x38a00000,address)
