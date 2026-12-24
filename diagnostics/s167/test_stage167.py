"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage167 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
class Pair(unittest.TestCase):
    def test_reference_paths(self):
        self.assertEqual([name for name,h in s.PAIR142],["s142/p00","s142/p10","s142/c.sh"])
        self.assertTrue(all(len(h)==64 for name,h in s.PAIR142))
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d,[])
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d,[])
    def test_buses(self):
        self.assertEqual(s.external("Protocol: FireWire"),"FireWire")
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")
        self.assertRaises(s.Stop,s.external,"Protocol: SATA")
    def test_mount(self):
        view="/dev/disk0s2 on / (hfs, local)\n/dev/disk2s2 on "+s.ROOT+" (hfs, local)"
        self.assertEqual(s.identify(view,[]),"disk2s2")
        for bad in (view.replace("disk2","disk0"),view+"\n"+view,view.replace("hfs","msdos")):
            self.assertRaises(s.Stop,s.identify,bad,[])
        self.assertRaises(s.Stop,s.identify,view,["SorbetG3-Test 1"])

    def test_missing_mount(self):
        self.assertRaises(s.Stop,s.identify,"/dev/disk0s2 on / (hfs, local)",[])
def fake_entries():
    names=[("_%s%03d"%("a" if i<23 else "cb" if i<26 else "d" if i<44 else "ga" if i<53 else "h" if i<69 else "m" if i<121 else "n" if i<135 else "q" if i<149 else "s" if i<184 else "t",i)).encode("ascii") for i in range(212)]
    names[26],names[69],names[70]=b"_close$UNIX2003",b"_kevent",b"_kqueue"
    names[53],names[184]=b"_getpid",b"_strlen"
    names[23],names[44],names[121]=b"_calloc",b"_free",b"_memcpy"
    names[135]=b"_pipe"
    names[149],names[211]=b"_read$UNIX2003",b"_write$UNIX2003"
    return [(s.SYSTEM,name,int(i>=6)) for i,name in enumerate(names)]

import struct

def exercise(b,mode):
    # Model only the emitted PPC32 instructions. Inject the loader callbacks,
    # slot values and library returns. Host tests do not run Leopard dyld.
    def word(i):
        return struct.unpack_from(">I",b,i)[0]
    thread=b.index(s.words(5,176,1,40))
    entry=word(thread+16)-4096
    init=word(4096+856)-4096
    assert (entry,init)==(1280,1792) and word(4944)==word(4948)==0
    expected={"zero":b"S167 zero init 212 entry 212 free OK\n",
              "copy":b"S167 copy init 212 entry 212 free OK\n"}[mode]
    def run(n,early,late,want,fault=None,index=0):
        memory={0x2350:0,0x2354:0}
        ptr=0x80004000
        heap=None
        calls=[]
        out=[]
        for phase in range(n+1):
            before=phase<n
            if not before:
                if fault=="missing":memory[0x2354]=0
                if fault=="changed":heap[index]^=1
            reads=[]
            pc=init if before else entry
            bad=early if before else late
            seen=[]
            r=[0x45454545]*32
            r[1]=0x100000
            lr=0xabcde000
            stack={}
            ctr=cmp=None
            start=len(calls)
            for step in range(1600):
                op=word(pc)
                pc+=4
                d=(op>>21)&31
                a=(op>>16)&31
                k=op&65535
                offset=k if k<32768 else k-65536
                if op==0x7c0802a6:
                    r[0]=lr
                elif op==0x9421ffa0:
                    stack[r[1]-96]=r[1]
                    r[1]-=96
                elif op==0x90010040:
                    stack[r[1]+64]=r[0]
                elif op==0x80010040:
                    r[0]=stack[r[1]+64]
                elif op==0x7c0803a6:
                    lr=r[0]
                elif op==0x7d8903a6:
                    ctr=r[12]
                elif op==0x4e800421:
                    assert r[1]==0x100000-96 and stack[r[1]]==0x100000
                    assert seen==list(range(212))
                    slot=(ctr-0x90000000)//4
                    assert ctr==0x90000000+4*slot
                    calls.append(slot)
                    if slot==23:
                        assert before and calls==[23] and r[3:5]==[4,4]
                        heap=[0,0,0,0]
                        if fault=="dirty":heap[index]=1
                        result=0 if fault=="null" else ptr
                    elif slot==121:
                        assert before and mode=="copy" and calls==[23,121]
                        assert r[3:6]==[ptr,7936,12] and reads==[0,1,2,3]
                        heap[:3]=struct.unpack_from(">3I",b,3840)
                        if fault=="corrupt":heap[index]^=1
                        result=ptr+4 if fault=="wrong" else ptr
                    else:
                        assert slot==44 and not before and want==41
                        assert r[3]==ptr and reads==[0,1,2,3]
                        assert heap==([0]*4 if mode=="zero" else list(struct.unpack(">3I",expected[:12]))+[0])
                        heap=None
                        result=0xaaaa
                    # Volatile registers need not survive the call.
                    for j in (0,3,4,5,6,7,8,9,10,11,12):
                        r[j]=0xabababab
                    lr=pc
                    ctr=cmp=None
                    r[3]=result
                elif op==0x7c063800:
                    cmp=r[6]-r[7]
                elif op==0x7c033000:
                    cmp=r[3]-r[6]
                elif op>>26==32:
                    addr=(r[a] if a else 0)+offset
                    if ptr<=addr<ptr+16:
                        assert heap is not None and addr%4==0
                        reads.append((addr-ptr)//4)
                        r[d]=heap[reads[-1]]
                    elif 7936<=addr<7948:
                        assert addr%4==0 and mode=="copy"
                        r[d]=word(addr-4096)
                    elif addr in memory:
                        r[d]=memory[addr]
                    else:
                        assert 0x2000<=addr<0x2350 and addr%4==0
                        i=(addr-0x2000)//4
                        if d==6:seen.append(i)
                        else:assert d==12 and i in (23,44,121) and len(seen)==212
                        r[d]=0 if bad==i else 0x90000000+4*i
                elif op>>26==36:
                    assert before and a==0 and k in memory
                    memory[k]=r[d]
                elif op>>26==14:
                    r[d]=(r[a] if a else 0)+offset
                elif op>>26==11:
                    cmp=(r[a] if r[a]<2**31 else r[a]-2**32)-offset
                elif op>>16 in (0x4182,0x4180,0x4082):
                    if {0x4182:cmp==0,0x4180:cmp<0,0x4082:cmp!=0}[op>>16]:
                        pc+=offset-4
                elif op==0x48000010:
                    pc+=12
                elif op==0x4e800020:
                    assert before and lr==0xabcde000 and r[1]==0x100000
                    size=0 if phase else (212 if early is None else early+1)
                    assert seen==list(range(size))
                    if phase or early is not None:
                        assert start==len(calls) and not reads
                    else:
                        copied=mode=="copy" and fault not in ("null","dirty")
                        assert calls==([23,121] if copied else [23])
                        count=0 if fault=="null" else index+1 if fault=="dirty" else 4
                        assert reads==list(range(count))+(list(range(index+1 if fault=="corrupt" else 4)) if copied and fault!="wrong" else [])
                        if want in (41,45,50,51):
                            assert memory=={0x2350:1,0x2354:ptr}
                    break
                elif op==0x44000002:
                    assert not before and r[1]==0x100000
                    if r[0]==4:
                        assert r[3]==1 and r[4]==7936 and r[5]==len(expected)
                        out.append(b[3840:3840+r[5]])
                    else:
                        assert r[0]==1 and r[3]==want,(want,r[3])
                        assert out==([expected] if want==41 else [])
                        assert seen==list(range({41:212,50:212,51:212,45:(late or 0)+1}.get(want,0)))
                        assert calls[start:]==([44] if want==41 else [])
                        assert reads==list(range(4 if want==41 else index+1 if want==50 else 0))
                        return
                elif op!=0x60000000:
                    raise AssertionError(hex(op))
            else:raise AssertionError("instruction limit")
        raise AssertionError("did not exit")
    cases=[(1,None,None,41),(0,None,None,44),(2,None,None,43),(3,None,None,43)]
    for i in range(212):
        cases.extend([(1,i,None,42),(1,None,i,45),(1,i,i,42)])
    cases.extend([(1,None,None,46,"null"),(1,None,None,51,"missing")])
    for i in range(4):
        cases.extend([(1,None,None,47,"dirty",i),(1,None,None,50,"changed",i)])
    if mode=="copy":
        cases.append((1,None,None,48,"wrong"))
        for i in range(4):cases.append((1,None,None,49,"corrupt",i))
    for case in cases:run(*case)
    return len(cases)


class Layout(unittest.TestCase):
    def test_models(self):
        for m in ("zero","copy"):
            self.assertEqual(exercise(s.build(fake_entries(),m),m),650 if m=="zero" else 655)
    def test_slots(self):
        images=[s.build(fake_entries(),m) for m in ("zero","copy")]
        self.assertEqual(images[0][4096:],images[1][4096:])
        for b in images:
            self.assertEqual(b[4096:8192],bytes(856)+s.words(0x1700)+bytes(3236))
            self.assertEqual(s.header(b,2),(0,[s.LOADER,s.BSM,s.GCC,s.SYSTEM]))
            for i in range(212):
                self.assertEqual(struct.unpack_from(">I",b,8192+12*212+4*i)[0],i)
    def test_init_address(self):
        for m in ("zero","copy"):
            b=s.build(fake_entries(),m)
            self.assertEqual(s.init_record(b),0x1700)
            for ptr in (0,0x1000,0x1701,0x1f00,0x2000):
                self.assertRaises(s.Stop,s.init_record,b[:4952]+s.words(ptr)+b[4956:])
    def test_init_section(self):
        b=s.build(fake_entries(),"copy")
        q=b.index(s.field("__mod_init_func"))
        for off,val in ((32,0),(36,8),(40,0),(40,len(b)),(56,0)):
            i=q+off
            self.assertRaises(s.Stop,s.init_record,b[:i]+s.words(val)+b[i+4:])
    def test_new_children(self):
        for m in ("zero","copy"):
            code=s.build(fake_entries(),m)[s.ENTRY:s.MESSAGE]
            self.assertEqual(code.count(s.words(0x4e800421)),2 if m=="zero" else 3)
            self.assertEqual(code.count(s.words(0x38e02000)),2)
    def test_consistent_tables(self):
        for m in ("zero","copy"):
            image=s.build(fake_entries(),m)
            self.assertEqual(s.digest(image),s.digest(s.build(fake_entries(),m)))
            self.assertLessEqual(28+struct.unpack_from(">I",image,20)[0],s.ENTRY)
    def test_wrapper_digest(self):
        self.assertEqual(s.digest((HERE/"c.sh").read_bytes()),s.WRAPPER)
    def test_prior_files(self):
        self.assertEqual([p for p,h in s.PRIOR166],["s166/pid","s166/length","s166/c.sh"])
        self.assertTrue(all(len(h)==64 for p,h in s.PRIOR166))
    def test_counts(self):
        for n in (0,6,211):
            self.assertRaises(s.Stop,s.build,fake_entries()[:n],"zero")
    def test_unsorted(self):
        entries=fake_entries()
        entries[2],entries[3]=entries[3],entries[2]
        self.assertRaises(s.Stop,s.build,entries,"zero")
    def test_provider(self):
        for index in (23,26,44,53,69,70,121,135,149,184,211):
            entries=fake_entries()
            entries[index]=(s.GCC,entries[index][1],1)
            self.assertRaises(s.Stop,s.build,entries,"copy")
    def test_names(self):
        for index in (23,26,44,53,69,70,121,135,149,184,211):
            entries=fake_entries()
            entries[index]=(s.SYSTEM,entries[index][1]+b"x",1)
            self.assertRaises(s.Stop,s.build,entries,"zero")
        self.assertRaises(s.Stop,s.build,fake_entries(),"other")
    def test_refuse_synthetic_digest(self):
        self.assertRaises(s.Stop,s.payload,str(HERE),fake_entries())

class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s167"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        self.entries=fake_entries()
        hashes=tuple(s.digest(s.build(self.entries,m)) for m in ("zero","copy"))
        for p in (patch.object(s,"IMAGE_HASHES",hashes),patch.object(s,"source_entries",return_value=self.entries),
                  patch.object(s,"ROOT",str(self.root)),patch.object(s,"target",return_value=self.key),
                  patch.object(s,"guard",return_value=(self.key,42))):
            p.start()
            self.addCleanup(p.stop)
    def stage(self,answer=True):
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            s.stage(str(HERE),lambda word:answer and word=="disk2s2")
        return log.getvalue()
    def test_y(self):
        log=io.StringIO()
        with patch("sys.stdin",io.StringIO("y\n")), contextlib.redirect_stdout(log):
            s.stage(str(HERE),s.prompt)
        self.assertIn("disk2s2",log.getvalue())
        self.assertIn("Proceed? [y/N]",log.getvalue())
        self.assertIn("G4 READY",log.getvalue())
        self.assertTrue(self.folder.is_dir())
    def test_confirm_variants(self):
        for reply in ("Y\n","yes\n","YES\r\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(s.prompt(self.key[0]))
    def test_cancel_default(self):
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s167 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE),self.entries):
            f=self.folder/n
            self.assertEqual(f.read_bytes(),b)
            self.assertEqual(bool(f.stat().st_mode&0o111),n!="c.sh")
    def test_verify_only(self):
        self.stage()
        stamp=[(x,x.stat().st_mtime_ns) for x in self.folder.iterdir()]
        self.assertIn("Verification only",self.stage(False))
        self.assertTrue(all(x.stat().st_mtime_ns==t for x,t in stamp))
    def test_decline(self):
        self.assertRaises(s.Stop,self.stage,False)
        self.assertFalse(self.folder.exists())
    def test_changed_device(self):
        with patch.object(s,"guard",side_effect=[(self.key,42),(self.key,43)]):
            self.assertRaises(s.Stop,self.stage)
        self.assertFalse(self.folder.exists())
    def test_link(self):
        self.folder.symlink_to(self.root)
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(list(self.root.iterdir()),[self.folder])
    def test_partial(self):
        self.folder.mkdir()
        f=self.folder/"p00"
        f.write_bytes(b"old")
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(f.read_bytes(),b"old")
    def test_modified(self):
        self.stage()
        f=self.folder/"c.sh"
        f.write_bytes(b"changed")
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(f.read_bytes(),b"changed")
    def test_unexpected(self):
        self.stage()
        (self.folder/"other").touch()
        self.assertRaises(s.Stop,self.stage)
    def test_early_failure(self):
        with patch.object(s,"create_only",side_effect=OSError()):
            self.assertRaises(OSError,self.stage)
        self.assertFalse((self.folder/"c.sh").exists())
    def test_race(self):
        self.folder.mkdir()
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE),self.entries))
        self.assertFalse(list(self.folder.iterdir()))
    def test_unknown_output(self):
        self.assertRaises(s.Stop,s.create_only,"../outside",b"x")

LIBRARY="dyld: Library not loaded: /usr/lib/libbsm.dylib"
LOADED="".join("dyld: loaded: "+path+"\n" for path in ("/s79/libbsm.dylib",
    "/SaharaCompat07/patched/libgcc_s.1.dylib","/SaharaCompat07/patched/libSystem.B.dylib",
    "/SaharaCompat07/patched/libmathCommon.A.dylib"))
CONTROL=LOADED+"S166 strlen init 212 entry 212 matched OK"
ZERO_OUT=LOADED+"S167 zero init 212 entry 212 free OK"
COPY_OUT=LOADED+"S167 copy init 212 entry 212 free OK"
class Console(unittest.TestCase):
    def probe(self,mount=MOUNTS,command="s167 c",identity=True,region="avoid",omit="",link=False,**changes):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("/s167/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/s166/length",tmp+"/libs")
            src=src.replace("-f /s79/libbsm.dylib","-f "+tmp+"/libbsm.dylib").replace("-L /s79/libbsm.dylib","-L "+tmp+"/libbsm.dylib")
            if omit!="bsm": (root/"libbsm.dylib").touch()
            m=root/"mount"
            m.write_text("#!/bin/bash\nprintf '%s\\n' '"+mount+"'\n")
            m.chmod(0o755)
            for name in ('zero','copy','libs'):
                if name==omit: continue
                f=root/name
                if link and name=='zero':
                    f.symlink_to(root/'libs')
                    continue
                f.write_text("""#!/bin/bash
echo "${0##*/} ${MOCK_LIBRARY_PATH-unset} $MOCK_SHARED_REGION $MOCK_NO_FIX_PREBINDING $MOCK_PRINT_LIBRARIES ${MOCK_PRINT_SEGMENTS-unset} ${MOCK_PRINT_INITIALIZERS-unset}" >> "$TRACE"
if [ "${0##*/}" = libs ]; then
    if [ -f "$TRACE.once" ]; then
        printf '%s\\n' "$A2_OUT"; exit "$A2_RC"
    fi
    : > "$TRACE.once"
    printf '%s\\n' "$A_OUT"; exit "$A_RC"
fi
if [ "${0##*/}" = copy ]; then
    printf '%s\\n' "$C_OUT" >&2; exit "$C_RC"
fi
printf '%s\\n' "$B_OUT" >&2; exit "$B_RC"
""")
                f.chmod(0o755)
            t=root/"trace"
            env={"PATH":"/usr/bin:/bin","MOCK_LIBRARY_PATH":"/SaharaCompat07/patched" if identity else "",
                 "MOCK_SHARED_REGION":region,"MOCK_NO_FIX_PREBINDING":"1","MOCK_PRINT_SEGMENTS":"1",
                 "MOCK_PRINT_INITIALIZERS":"1","TRACE":str(t),
                 "A_OUT":CONTROL,"A2_OUT":CONTROL,"A_RC":"41","A2_RC":"41",
                 "B_OUT":ZERO_OUT,"B_RC":"41","C_OUT":COPY_OUT,"C_RC":"41"}
            env.update(changes)
            src=src.replace('DYLD_','MOCK_')
            command+="\ncode=$?; echo parent=$MOCK_LIBRARY_PATH,$MOCK_PRINT_SEGMENTS; exit $code"
            r=subprocess.run(["bash","-c",src+"\n"+command],env=env,stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT,text=True,timeout=6)
            r.stdout=r.stdout.replace(tmp+"/","<test>/")
            self.trace=t.read_text().splitlines() if t.exists() else []
            return r
    def test_sequence(self):
        r=self.probe()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(self.trace,[x+" /s79:/SaharaCompat07/patched avoid 1 1 unset unset" for x in ('libs','zero','copy','libs')])
        self.assertIn("parent=/SaharaCompat07/patched,1",r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),4)
        self.assertIn("S167 END. All matched=yes",r.stdout)
    def test_b_failed(self):
        r=self.probe(B_OUT=LIBRARY,B_RC="133")
        self.assertIn("S167 C skipped",r.stdout)
        self.assertIn("S167 A2 status=41",r.stdout)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(len(self.trace),3)
    def test_c_failed(self):
        r=self.probe(C_OUT=LIBRARY,C_RC="133")
        self.assertIn(LIBRARY,r.stdout)
        self.assertIn("S167 END. All matched=no",r.stdout)
        self.assertIn("S167 A2 status=41",r.stdout)
    def test_missing_path(self):
        for line in LOADED.splitlines():
            r=self.probe(C_OUT=COPY_OUT.replace(line,"unknown"))
            self.assertIn("S167 C status=41 marker=yes paths=no",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_mismatch(self):
        r=self.probe(B_RC="43",B_OUT=LOADED)
        self.assertIn("S167 C skipped",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_check_alias(self):
        short=self.probe(command="s167 c")
        long=self.probe(command="s167 check")
        self.assertEqual((short.returncode,long.returncode),(0,0))
        self.assertEqual(short.stdout,long.stdout)
    def test_invalid_commands(self):
        for command in ("s167","s167 s","s167 c c","s167 check extra","s167 x","s167 C"):
            r=self.probe(command=command)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_control_sequence(self):
        wrong=CONTROL.replace("init 212","init 211")
        self.assertIn("S167 STOP. First control failed",self.probe(A_OUT=wrong).stdout)
        self.assertIn("S167 STOP. Final control failed",self.probe(A2_OUT=wrong).stdout)
    def test_missing_parts(self):
        for n in ("copy ","init ","212 ","entry ","OK"):
            self.assertIn("S167 END. All matched=no",self.probe(C_OUT=COPY_OUT.replace(n,"")).stdout)
    def test_stale_control(self):
        self.assertIn("S167 C skipped",self.probe(B_OUT=CONTROL).stdout)
    def test_wrong_count(self):
        self.assertIn("S167 END. All matched=no",self.probe(C_OUT=COPY_OUT.replace("212","211")).stdout)
    def test_interrupted_scan(self):
        self.assertIn("S167 C status=42 marker=no", self.probe(C_OUT=LOADED,C_RC="42").stdout)
    def test_failed_init(self):
        for code in ("42","43","44","45","46","47","48","49","50","51"):
            self.assertIn("S167 C skipped",self.probe(B_RC=code).stdout)
    def test_confirmation_control(self):
        r=self.probe(A2_OUT=CONTROL.replace("entry ",""))
        self.assertIn("S167 STOP. Final control failed",r.stdout)
    def test_missing_init(self):
        self.assertIn("S167 C status=44 marker=no", self.probe(C_RC="44",C_OUT=LOADED).stdout)
    def test_early_exit(self):
        self.assertIn("S167 END. All matched=no", self.probe(C_RC="0").stdout)
    def test_delayed_marker(self):
        self.assertIn("S167 C skipped",self.probe(B_OUT=ZERO_OUT.replace("free OK","free failed")).stdout)
    def test_zero_error(self):
        for rc in (42,43,44,45,46,47,48,49,50,51,126,127,133):
            r=self.probe(B_RC=str(rc),B_OUT=LOADED)
            self.assertIn("S167 C skipped",r.stdout)
            self.assertIn("S167 A2 status=41",r.stdout)
    def test_copy_errors(self):
        for rc in (42,43,44,45,46,47,48,49,50,51,126,127,133):
            r=self.probe(C_RC=str(rc),C_OUT=LOADED)
            self.assertIn("S167 C status=%d marker=no paths=yes"%rc,r.stdout)
            self.assertIn("S167 A2 status=41",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_interchanged(self):
        r=self.probe(B_OUT=COPY_OUT)
        self.assertIn("S167 C skipped",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_marker_wrong(self):
        for out in (ZERO_OUT,COPY_OUT+" extra",CONTROL):
            self.assertIn("S167 C status=41 marker=no",self.probe(C_OUT=out).stdout)
    def test_empty_slot(self):
        r=self.probe(C_RC="42",C_OUT=LOADED)
        self.assertIn("S167 C status=42 marker=no paths=yes",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_control(self):
        for kwargs in (dict(A_RC="133"),dict(A_OUT="S166 strlen init 212 entry 212 matched OK"),dict(A_OUT=CONTROL[:-1])):
            r=self.probe(**kwargs)
            self.assertNotIn("S167 B ",r.stdout)
            self.assertNotIn("S167 END",r.stdout)
            self.assertEqual(len(self.trace),1)
    def test_recovery(self):
        r=self.probe(A2_RC="2")
        self.assertNotIn("S167 END",r.stdout)
        self.assertIn("S167 STOP",r.stdout)
    def test_mounts(self):
        for value in ("",MOUNTS.replace("read-only","read-write"),MOUNTS+"\nother",MOUNTS+"\n"+MOUNTS):
            r=self.probe(mount=value)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_environment(self):
        for kwargs in (dict(identity=False),dict(region=""),dict(command="s167 acc"),dict(MOCK_NO_FIX_PREBINDING="0")):
            r=self.probe(**kwargs)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_inputs(self):
        for kwargs in (dict(omit='bsm'),dict(omit='zero'),dict(omit='copy'),dict(omit='libs'),dict(link=True)):
            self.assertNotEqual(self.probe(**kwargs).returncode,0)
            self.assertFalse(self.trace)
if __name__=="__main__":
    unittest.main()
