"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage164 as s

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
    names=[("_%s%03d"%("a" if i<26 else "d" if i<69 else "m" if i<135 else "q" if i<149 else "t",i)).encode("ascii") for i in range(212)]
    names[26],names[69],names[70]=b"_close$UNIX2003",b"_kevent",b"_kqueue"
    names[135]=b"_pipe"
    names[149],names[211]=b"_read$UNIX2003",b"_write$UNIX2003"
    return [(s.SYSTEM,name,int(i>=6)) for i,name in enumerate(names)]

class Layout(unittest.TestCase):
    def test_slots(self):
        import struct
        images=[s.build(fake_entries(),m) for m in ("ab","ba")]
        self.assertEqual(images[0][4096:],images[1][4096:])
        for b in images:
            self.assertEqual(b[4096:8192],bytes(4096))
            self.assertEqual(s.header(b,2),(0,[s.LOADER,s.BSM,s.GCC,s.SYSTEM]))
            scan=struct.unpack_from(">7I",b,s.ENTRY)
            self.assertEqual(scan[:3],(0x38e02000,0x80c70000,0x2c060000))
            self.assertEqual(scan[4:],(0x38e70004,0x2c072350,0x4180ffec))
            self.assertEqual(scan[3]>>16,0x4182)
            failure=s.ENTRY+12+(scan[3]&65535)
            self.assertEqual(struct.unpack_from(">I",b,failure)[0],0x3860002a)
            for i in range(212):
                self.assertEqual(struct.unpack_from(">I",b,8192+12*212+4*i)[0],i)
    def test_io_counts(self):
        for mode,reads,polls in (("ab",2,6),("ba",2,6)):
            b=s.build(fake_entries(),mode)
            code=b[s.ENTRY:s.MESSAGE]
            self.assertEqual(b[s.MESSAGE:s.MESSAGE+4],b"S164")
            for slot,count in ((149,reads),(211,3),(69,polls),(26,5),(70,1),(135,2)):
                self.assertEqual(code.count(s.words(0x81802000+slot*4,0x7d8903a6,0x4e800421)),count)
    def test_pair_offsets(self):
        for mode in ("ab","ba"):
            code=s.build(fake_entries(),mode)[s.ENTRY:s.MESSAGE]
            def transfer(fd,addr,size,slot):
                return s.words(0x80610000+fd,addr,0x38a00000+size,0x81802000+4*slot,0x7d8903a6,0x4e800421)
            a=[transfer(72,0x38800000+s.PAGE+s.MESSAGE,2,211),transfer(68,0x388100b0,2,149)]
            b=[transfer(80,0x38800002+s.PAGE+s.MESSAGE,1,211),transfer(76,0x388100b2,2,149)]
            append=transfer(80,0x38800003+s.PAGE+s.MESSAGE,1,211)
            positions=[code.index(step) for step in ([a[0],b[0],append,a[1],b[1]] if mode=="ab" else [b[0],a[0],append,b[1],a[1]])]
            self.assertEqual(positions,sorted(positions))
    def test_pair_call_order(self):
        import struct
        for mode in ("ab","ba"):
            code=s.build(fake_entries(),mode)[s.ENTRY:s.MESSAGE]
            slots=list(struct.unpack(">%dI"%(len(code)//4),code))
            calls=[(op-0x81802000)//4 for op in slots if 0x81802000<=op<0x81802400]
            self.assertEqual(calls,[70,135,135,69,69]+[211,211,69,211,69,149,69,149,69]+[26]*5)
    def test_event_capacity(self):
        for mode in ("ab","ba"):
            code=s.build(fake_entries(),mode)[s.ENTRY:s.MESSAGE]
            self.assertEqual(code.count(s.words(0x38c10080,0x38e00002,0x39010054)),6)
            self.assertEqual(code.count(s.words(0x38810060,0x38a00001)),2)
    def test_channel_tags(self):
        for mode in ("ab","ba"):
            code=s.build(fake_entries(),mode)[s.ENTRY:s.MESSAGE]
            for tag in (164,165):
                self.assertEqual(code.count(s.words(0x38e00000+tag,0x90e10070)),1)
                self.assertEqual(code.count(s.words(0x80c10090,0x2c060000+tag)),2+int(tag==(165 if mode=="ab" else 164)))
                self.assertEqual(code.count(s.words(0x80c100a4,0x2c060000+tag)),2)
    def test_event_counts(self):
        for mode in ("ab","ba"):
            code=s.build(fake_entries(),mode)[s.ENTRY:s.MESSAGE]
            call=s.words(0x81802000+69*4,0x7d8903a6,0x4e800421)
            self.assertEqual([part[:4] for part in code.split(call)[1:]],[s.words(0x2c030000+n) for n in [0,0,2,2,1,0]])
    def test_prior_files(self):
        self.assertEqual([p for p,h in s.PRIOR163],["s163/ab","s163/ba","s163/c.sh"])
        self.assertTrue(all(len(h)==64 for p,h in s.PRIOR163))
    def test_counts(self):
        for n in (0,6,211):
            self.assertRaises(s.Stop,s.build,fake_entries()[:n],"ab")
    def test_unsorted(self):
        entries=fake_entries()
        entries[2],entries[3]=entries[3],entries[2]
        self.assertRaises(s.Stop,s.build,entries,"ab")
    def test_provider(self):
        for index in (26,69,70,135,149,211):
            entries=fake_entries()
            entries[index]=(s.GCC,entries[index][1],1)
            self.assertRaises(s.Stop,s.build,entries,"ba")
    def test_names(self):
        for index in (26,69,70,135,149,211):
            entries=fake_entries()
            entries[index]=(s.SYSTEM,entries[index][1]+b"x",1)
            self.assertRaises(s.Stop,s.build,entries,"ab")
        self.assertRaises(s.Stop,s.build,fake_entries(),"other")
    def test_refuse_synthetic_digest(self):
        self.assertRaises(s.Stop,s.payload,str(HERE),fake_entries())

class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s164"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        self.entries=fake_entries()
        hashes=tuple(s.digest(s.build(self.entries,m)) for m in ("ab","ba"))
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s164 disk2s2\n","yesterday\n"):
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
CONTROL=LOADED+"S163 AB both A1 B2 then A1 B3 left B3 quiet OK"
AB_OUT=LOADED+"S164 AB both A2 B1 then A2 B2 left B2 quiet OK"
BA_OUT=LOADED+"S164 BA both A2 B1 then A2 B2 left A2 quiet OK"
class Console(unittest.TestCase):
    def probe(self,mount=MOUNTS,command="s164 c",identity=True,region="avoid",omit="",link=False,**changes):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("/s164/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/s163/ab",tmp+"/libs")
            src=src.replace("-f /s79/libbsm.dylib","-f "+tmp+"/libbsm.dylib").replace("-L /s79/libbsm.dylib","-L "+tmp+"/libbsm.dylib")
            if omit!="bsm": (root/"libbsm.dylib").touch()
            m=root/"mount"
            m.write_text("#!/bin/bash\nprintf '%s\\n' '"+mount+"'\n")
            m.chmod(0o755)
            for name in ('ab','ba','libs'):
                if name==omit: continue
                f=root/name
                if link and name=='ab':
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
if [ "${0##*/}" = ba ]; then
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
                 "B_OUT":AB_OUT,"B_RC":"41","C_OUT":BA_OUT,"C_RC":"41"}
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
        self.assertEqual(self.trace,[x+" /s79:/SaharaCompat07/patched avoid 1 1 unset unset" for x in ('libs','ab','ba','libs')])
        self.assertIn("parent=/SaharaCompat07/patched,1",r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),4)
        self.assertIn("S164 END. All matched=yes",r.stdout)
    def test_b_failed(self):
        r=self.probe(B_OUT=LIBRARY,B_RC="133")
        self.assertIn("S164 C skipped",r.stdout)
        self.assertIn("S164 A2 status=41",r.stdout)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(len(self.trace),3)
    def test_c_failed(self):
        r=self.probe(C_OUT=LIBRARY,C_RC="133")
        self.assertIn(LIBRARY,r.stdout)
        self.assertIn("S164 END. All matched=no",r.stdout)
        self.assertIn("S164 A2 status=41",r.stdout)
    def test_missing_path(self):
        for line in LOADED.splitlines():
            r=self.probe(C_OUT=BA_OUT.replace(line,"unknown"))
            self.assertIn("S164 C status=41 marker=yes paths=no",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_mismatch(self):
        r=self.probe(B_RC="43",B_OUT=LOADED)
        self.assertIn("S164 C skipped",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_check_alias(self):
        short=self.probe(command="s164 c")
        long=self.probe(command="s164 check")
        self.assertEqual((short.returncode,long.returncode),(0,0))
        self.assertEqual(short.stdout,long.stdout)
    def test_invalid_commands(self):
        for command in ("s164","s164 s","s164 c c","s164 check extra","s164 x","s164 C"):
            r=self.probe(command=command)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_control_sequence(self):
        wrong=CONTROL.replace("left B3","left A1")
        self.assertIn("S164 STOP. First control failed",self.probe(A_OUT=wrong).stdout)
        self.assertIn("S164 STOP. Final control failed",self.probe(A2_OUT=wrong).stdout)
    def test_missing_transitions(self):
        for n in ("both ","B1 ","A2 ","then ","B2 ","left ","quiet "):
            self.assertIn("S164 END. All matched=no",self.probe(C_OUT=BA_OUT.replace(n,"")).stdout)
    def test_failed_pair(self):
        for changed in ("A1 B2","A2","B2 B2","A2 A2"):
            r=self.probe(B_OUT=AB_OUT.replace("A2 B1",changed))
            self.assertIn("S164 C skipped",r.stdout)
            self.assertIn("S164 END. All matched=no",r.stdout)
    def test_old_topup_rejected(self):
        r=self.probe(C_OUT=LOADED+"S163 BA both A1 B2 then A1 B3 left A1 quiet OK")
        self.assertIn("S164 C status=41 marker=no paths=yes",r.stdout)
        self.assertIn("S164 END. All matched=no",r.stdout)
    def test_wrong_remaining(self):
        for changed in ("left B2","left A3","left A1"):
            r=self.probe(C_OUT=BA_OUT.replace("left A2",changed))
            self.assertNotEqual(r.returncode,0)
            self.assertIn("S164 END. All matched=no",r.stdout)
    def test_wrong_first_drain(self):
        self.assertIn("S164 C skipped",self.probe(B_OUT=AB_OUT.replace("left B2","left A2")).stdout)
    def test_confirmation_control(self):
        r=self.probe(A2_OUT=CONTROL.replace("quiet ",""))
        self.assertIn("S164 STOP. Final control failed",r.stdout)
    def test_stale_after_append(self):
        for change in ("A2 B1","A1 B2","A2 B3","B2","A2 A2"):
            r=self.probe(B_OUT=AB_OUT.replace("then A2 B2","then "+change))
            self.assertIn("S164 C skipped",r.stdout)
            self.assertIn("S164 END. All matched=no",r.stdout)
    def test_append_count_failure(self):
        r=self.probe(C_RC="57",C_OUT=BA_OUT)
        self.assertIn("S164 END. All matched=no",r.stdout)
    def test_equal_counts_wrong_survivor(self):
        r=self.probe(C_OUT=BA_OUT.replace("left A2","left B2"))
        self.assertIn("S164 C status=41 marker=no paths=yes",r.stdout)
        self.assertIn("S164 A2 status=41 marker=yes paths=yes",r.stdout)
        self.assertIn("S164 END. All matched=no",r.stdout)
    def test_ab_error(self):
        for rc in range(43,58):
            r=self.probe(B_RC=str(rc),B_OUT=LOADED)
            self.assertIn("S164 C skipped",r.stdout)
            self.assertIn("S164 A2 status=41",r.stdout)
    def test_ba_errors(self):
        for rc in range(43,58):
            r=self.probe(C_RC=str(rc),C_OUT=LOADED)
            self.assertIn("S164 C status=%d marker=no paths=yes"%rc,r.stdout)
            self.assertIn("S164 A2 status=41",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_interchanged(self):
        r=self.probe(B_OUT=BA_OUT)
        self.assertIn("S164 C skipped",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_marker_wrong(self):
        for out in (AB_OUT,BA_OUT+" extra",CONTROL):
            self.assertIn("S164 C status=41 marker=no",self.probe(C_OUT=out).stdout)
    def test_empty_slot(self):
        r=self.probe(C_RC="42",C_OUT=LOADED)
        self.assertIn("S164 C status=42 marker=no paths=yes",r.stdout)
        self.assertNotEqual(r.returncode,0)
    def test_control(self):
        for kwargs in (dict(A_RC="133"),dict(A_OUT="S163 AB both A1 B2 then A1 B3 left B3 quiet OK"),dict(A_OUT=CONTROL[:-1])):
            r=self.probe(**kwargs)
            self.assertNotIn("S164 B ",r.stdout)
            self.assertNotIn("S164 END",r.stdout)
            self.assertEqual(len(self.trace),1)
    def test_recovery(self):
        r=self.probe(A2_RC="2")
        self.assertNotIn("S164 END",r.stdout)
        self.assertIn("S164 STOP",r.stdout)
    def test_mounts(self):
        for value in ("",MOUNTS.replace("read-only","read-write"),MOUNTS+"\nother",MOUNTS+"\n"+MOUNTS):
            r=self.probe(mount=value)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_environment(self):
        for kwargs in (dict(identity=False),dict(region=""),dict(command="s164 acc"),dict(MOCK_NO_FIX_PREBINDING="0")):
            r=self.probe(**kwargs)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_inputs(self):
        for kwargs in (dict(omit='bsm'),dict(omit='ab'),dict(omit='ba'),dict(omit='libs'),dict(link=True)):
            self.assertNotEqual(self.probe(**kwargs).returncode,0)
            self.assertFalse(self.trace)
if __name__=="__main__":
    unittest.main()
