"""Synthetic PPC32 IPv6 socket, flags, close and guard outcomes."""
import struct
import unittest
import boot1400 as p

def model(kid=3, wait=3, status=0, fd=5, open_error=False, events=None, fail=-1,
          short=-1, damage=0, start=0x1740, q=4, query=0, flags=9, closed=0):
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
        elif op==40:
            assert imm==96 and a==1
            r[d]=mem[r[a]+imm]>>16
        elif op==28:
            r[a]=r[d]&(w&65535)
            cmp=r[a]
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
                elif dst==0x9880:
                    assert observed==['wait'] and r[3:6]==[30,2,0]
                    observed.append("socket")
                    value=q
                elif dst==0x9660:
                    assert observed==["wait","socket"]
                    assert r[3]==q and r[4]&0xffffffff==0xc0206911 and r[5]==r[1]+80
                    assert mem[r[1]+76]==wait and mem[r[1]+112]==0x5a5a
                    req=struct.pack(">8I",*[mem[r[1]+j]&0xffffffff for j in range(80,112,4)])
                    assert req==b'lo0'+bytes(29)
                    if flags is not None:mem[r[1]+96]=flags<<16
                    value=query
                    observed.append("get")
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


UP=[b'6',b'G',b' UP HOLD\n']
DOWN=[b'6',b'G',b' DOWN HOLD\n']
STOP=b' STOP\n'
ALL=['wait','socket','get','close']

class IPv6Boot(unittest.TestCase):
    def test_01_up(self):
        self.assertEqual(model(),(UP,ALL))
    def test_02_down(self):
        self.assertEqual(model(flags=8),(DOWN,ALL))
    def test_03_other_bits(self):
        for bits in (0x8048,0xffff,0x8049,0xfffe,0x48,0x804b):
            self.assertEqual(model(flags=bits),(UP if bits&1 else DOWN,ALL))
    def test_04_no_loopback(self):
        for bits in (None,0,1,2,0xfff7):
            self.assertEqual(model(flags=bits),(UP[:2]+[STOP],ALL))
    def test_05_no_call_on_exit(self):
        for n in range(1,256):
            self.assertEqual(model(status=n<<8),([STOP],['wait']))
    def test_06_unusual_wait(self):
        for st in (None,-1,4,15,127):
            self.assertEqual(model(status=st),([STOP],['wait']))
    def test_07_pid(self):
        for pid in (-1,0,4,32):
            self.assertEqual(model(wait=pid),([STOP],['wait']))
        self.assertEqual(model(kid=-1),([STOP],[]))
    def test_08_console(self):
        self.assertEqual(model(open_error=True),([STOP],['wait']))
        for n in range(3):self.assertEqual(model(fd=n),([STOP],['wait']))
    def test_09_socket_error(self):
        self.assertEqual(model(q=-1),([STOP],ALL[:2]))
    def test_10_no_stdio(self):
        for n in range(3):self.assertEqual(model(q=n),([STOP],ALL[:2]+['close']))
    def test_11_no_alias(self):
        self.assertEqual(model(q=5),([STOP],ALL[:2]))
    def test_12_descriptors(self):
        for n in [3,4,19,511]:
            self.assertEqual(model(q=n),(UP,ALL))
    def test_13_query_error(self):
        for n in (-1,1):
            self.assertEqual(model(query=n),([b'6',STOP],ALL))
    def test_14_close_error(self):
        for n in (-1,1):
            self.assertEqual(model(closed=n),(UP[:2]+[STOP],ALL))
    def test_15_close_on_error(self):
        self.assertEqual(model(query=-1,closed=-1),([b'6',STOP],ALL))
    def test_16_write_error(self):
        self.assertEqual(model(fail=0),([b'',STOP],ALL[:2]+['close']))
        self.assertEqual(model(fail=1),([b'6',b'',STOP],ALL))
    def test_17_short_write(self):
        self.assertEqual(model(short=0),([b'',STOP],ALL[:2]+['close']))
        self.assertEqual(model(short=1),([b'6',b'',STOP],ALL))
    def test_18_final_output(self):
        self.assertEqual(model(fail=2),(UP[:2]+[b''],ALL))
        self.assertEqual(model(short=2),(UP[:2]+[UP[-1][:-1]],ALL))
    def test_19_saved_values(self):
        for offset in (56,60,64,76,112):
            self.assertEqual(model(damage=offset),(UP[:2]+[STOP],ALL))
    def test_20_name(self):
        self.assertEqual(model(damage=80),(UP[:2]+[STOP],ALL))
    def test_21_layout(self):
        trace,resume=p.loop1400(0x1740,0x38a00000,0x9880,0x9660,0x9600)
        self.assertEqual((len(trace),resume),(497,0x1774))
        self.assertIn(p.words(0x3860001e,0x38800002,0x38a00000),trace)
        self.assertEqual(trace[-2:],b'6G')
        self.assertIn(p.words(0x3c80c020,0x60846911),trace)
        self.assertNotIn(p.words(0x60846910),trace)
        self.assertNotIn(p.words(0x6084691a),trace)
    def test_22_move(self):
        for start in (0x1100,0x1400,0x1e00):
            self.assertEqual(model(start=start),(UP,ALL))
    def test_23_invalid_start(self):
        for start in (0xff0,0x1741,0x1e10):
            self.assertRaises(p.Stop,p.fixture,start)
    def test_24_invalid_setup(self):
        for w in (0x44000002,0x48000001,0x4e800020):
            self.assertRaises(p.Stop,p.loop1400,0x1740,w,0x9880,0x9660,0x9600)
    def test_25_all_flag_combinations(self):
        for low in range(16):
            result=(UP if low&1 else DOWN) if low&8 else UP[:2]+[STOP]
            self.assertEqual(model(flags=0x8000|low),(result,ALL))
