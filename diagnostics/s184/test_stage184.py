"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage184 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
VERS=tuple((2,0x110000+i,0x10000+i) for i in range(6))
def entries():
    names={(2,0,0):"_kCFBooleanTrue",(2,1,0):"_CFBooleanGetTypeID",
           (2,1,1):"_CFGetTypeID",(2,1,2):"_CFBooleanGetValue",
           (2,0,1):"__kCFSystemVersionBuildVersionKey",
           (2,1,3):"_CFStringGetTypeID",(2,1,4):"_CFStringGetCString"}
    return [(names.get((i,lazy,j),"_test_%03d_%d_%03d"%(i,lazy,j)),i,lazy)
            for i,row in enumerate(s.COUNTS,1) for lazy,n in enumerate(row) for j in range(n)]

def fixture(paths=s.CTL,sub=10,items=None):
    if items is None:items=entries()
    table=s.request(14,s.LOADER)+b"".join(s.request(12,p,v) for p,v in zip(paths,VERS))
    sym=b""
    strings=b"\x00"
    for name,provider,lazy in items:
        sym+=s.struct.pack(">IBBHI",len(strings),1,0,provider*256+lazy,0)
        strings+=name.encode()+b"\x00"
    off=28+len(table)+104
    table+=s.words(2,24,off,len(items),off+len(sym),len(strings))
    table+=s.words(11,80,0,0,0,0,0,len(items),*([0]*12))
    return s.words(0xfeedface,18,sub,2,len(paths)+3,len(table),0x85)+table+sym+strings

def lib(i):
    return s.words(0xfeedface,18,10,6,1,8,0,0,8)+bytes(range(256))+bytes([i])
OLD=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

CONTROLS=tuple((key,s.slot_image(group,VERS)) for (key,n),group in zip(s.SETS,s.groups(fixture())))

OLDER=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,previous=True)) for mode in s.PREV_MODES)
IMAGES=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode)) for mode in s.MODES)

class Pair(unittest.TestCase):
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d,IMAGES)
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d,IMAGES)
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
class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s184"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"old_boolean",return_value=[]),patch.object(s,"old_slots",return_value=[]),patch.object(s,"probes",return_value=IMAGES),patch.object(s,"old_copies",return_value=[]),patch.object(s,"prior",return_value=[]),
                  patch.object(s,"preflight",return_value=((self.key,42),VERS)),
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s184 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE),IMAGES):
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
        with patch.object(s,"guard",side_effect=[(self.key,43)]):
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
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE),IMAGES))
        self.assertFalse(list(self.folder.iterdir()))
    def test_unknown_output(self):
        self.assertRaises(s.Stop,s.create_only,"../outside",b"x")

    def test_hardlink(self):
        self.stage()
        (self.root/"other").hardlink_to(self.folder/"c.sh")
        self.assertRaises(s.Stop,self.stage)
    def test_post_change(self):
        with patch.object(s,"guard",side_effect=[(self.key,42),(self.key,43)]):
            self.assertRaises(s.Stop,self.stage)
    def test_exclusive(self):
        old=os.getcwd()
        try:
            os.chdir(self.root)
            Path("c.sh").write_bytes(b"old")
            self.assertRaises(FileExistsError,s.create_only,"c.sh",b"new")
            self.assertEqual(Path("c.sh").read_bytes(),b"old")
        finally:
            os.chdir(old)

class Volume(unittest.TestCase):
    def setUp(self):
        from struct import pack
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        pins=[]
        for rel,h in s.PINS:
            f=self.root/rel
            f.parent.mkdir(exist_ok=True,parents=True)
            data=pack(">9I",0xfeedface,18,0 if rel=="bin/bash" else 10,2,1,8,0,0,8)
            if rel=="bin/launchctl":data=fixture()
            for i,(leaf,source) in enumerate(s.PRIVATE):
                if rel==source:data=lib(i)
            f.write_bytes(data)
            f.chmod(0o755)
            pins.append((rel,s.digest(data)))
        for path,target in ((s.ZLIB,"libz.1.2.3.dylib"),(s.CXX,"libstdc++.6.0.4.dylib")):
            (self.root/path).symlink_to(target)
        for name,indices in s.PROBES:
            f=self.root/"s180"/name
            f.write_bytes(s.build(indices,VERS))
            f.chmod(0o755)
        for name,blob in CONTROLS:
            f=self.root/"s182"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in OLDER:
            f=self.root/"s183"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in OLD:
            f=self.root/"s181"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        guard=patch.multiple(s,PINS=tuple(pins),ROOT=str(self.root))
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)
    def run_stage(self,reply=True):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.stage(str(HERE),lambda word:reply)
        return out.getvalue()
    def test_only_addition(self):
        before={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        self.assertIn("S184 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        for name,blob in s.payload(str(HERE),IMAGES):
            self.assertEqual(after.pop(self.root/"s184"/name)[1],blob)
        self.assertEqual(before,after)
    def test_182_control_changes(self):
        for name,blob in CONTROLS:
            f=self.root/"s182"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s184").exists())
    def test_182_change_at_prompt(self):
        def answer(dev):
            (self.root/"s182/full").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s184").exists())
    def test_183_control_changes(self):
        for name,blob in OLDER:
            f=self.root/"s183"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s184").exists())
    def test_183_change_at_prompt(self):
        def answer(dev):
            (self.root/"s183/value").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s184").exists())
    def test_old_programs(self):
        for name,indices in s.PROBES:
            f=self.root/"s180"/name
            data=f.read_bytes()
            f.write_bytes(data[:-1]+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s184").exists())
    def test_old_probe_changed(self):
        def change(dev):
            (self.root/"s180/base").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),change)
        self.assertFalse((self.root/"s184").exists())
    def test_private_change(self):
        self.run_stage()
        (self.root/"s181/CoreFoundation").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_stage)
        self.assertEqual((self.root/"s181/CoreFoundation").read_bytes(),b"changed")
    def test_wrong_alias(self):
        (self.root/s.ZLIB).unlink()
        (self.root/s.ZLIB).symlink_to("libz.1.2.4.dylib")
        self.assertRaises(s.Stop,self.run_stage)
    def test_override(self):
        (self.root/"s79/IOKit").touch()
        self.assertRaises(s.Stop,self.run_stage)
    def test_not_executable(self):
        self.run_stage()
        (self.root/"s181/libedit.2.dylib").chmod(0o644)
        self.assertRaises(s.Stop,self.run_stage)
    def test_all_pins(self):
        for rel,h in s.PINS:
            f=self.root/rel
            data=f.read_bytes()
            f.write_bytes(b"changed")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s184").exists())
    def test_armed(self):
        for rel in s.ABSENT:
            f=self.root/rel
            f.touch()
            self.assertRaises(s.Stop,self.run_stage)
            f.unlink()
    def test_unexpected_mode(self):
        (self.root/"bin/sh").chmod(0o4777)
        self.assertRaises(s.Stop,self.run_stage)
    def test_link(self):
        f=self.root/"bin/launchctl"
        f.unlink()
        f.symlink_to("sh")
        self.assertRaises(s.Stop,self.run_stage)
    def test_change_after_yes(self):
        def answer(dev):
            (self.root/"sbin/launchd").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s184").exists())
    def test_pin(self):
        wrapper=(HERE/"stage184.sh").read_text()
        self.assertIn(s.digest((HERE/"stage184.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage184.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage184.py").read_text())

class Builder(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(s.metadata(fixture()),VERS)
    def test_order(self):
        self.assertRaises(s.Stop,s.metadata,fixture(s.CTL[::-1]))
    def test_missing(self):
        self.assertRaises(s.Stop,s.metadata,fixture(s.CTL[:-1]))
    def test_wrong_cpu(self):
        self.assertRaises(s.Stop,s.metadata,fixture(sub=0))
    def test_fat(self):
        t=fixture()
        fat=s.words(0xcafebabe,1,18,10,4096,len(t),12).ljust(4096,s.ZERO)+t
        self.assertEqual(s.metadata(fat),VERS)
        self.assertRaises(s.Stop,s.metadata,fat[:-1])
    def test_versions(self):
        for key,indices in s.PROBES:
            a=s.build(indices,VERS)
            self.assertEqual(len(a),12288)
            self.assertEqual(s.header(a,2)[0],0)
            pos=28
            got=[]
            for i in range(s.struct.unpack_from(">I",a,16)[0]):
                cmd,n=s.struct.unpack_from(">II",a,pos)
                if cmd==12:got.append(s.struct.unpack_from(">III",a,pos+12))
                if cmd==5:self.assertEqual(s.struct.unpack_from(">I",a,pos+16)[0],4096+s.ENTRY)
                pos+=n
            self.assertLessEqual(pos,s.ENTRY)
            self.assertEqual(got,[VERS[i] for i in indices+(4,5)])
            self.assertEqual(a[s.MESSAGE:s.MESSAGE+len(s.MARK)],b"S180 marker\n")
            self.assertEqual(a[s.ENTRY:s.ENTRY+40],s.marker())
    def test_fixed_cases(self):
        self.assertRaises(s.Stop,s.build,(3,1),VERS)
        self.assertRaises(s.Stop,s.build,(),VERS[:1])
    def test_output(self):
        files=s.payload(str(HERE),IMAGES)
        self.assertEqual([k for k,b in files],list(s.MODES)+["c.sh"])
        self.assertEqual(len(set(b for k,b in files)),4)
        self.assertRaises(s.Stop,s.payload,str(HERE),IMAGES[:-1])
    def test_private_set(self):
        self.assertEqual(tuple(name for name,rel in s.PRIVATE),s.NAMES)
        self.assertEqual(len(set(s.NAMES)),8)
        self.assertTrue(all(rel in dict(s.PINS) for name,rel in s.PRIVATE))
        self.assertEqual(dict(s.PRIVATE)['libz.1.dylib'],'usr/lib/libz.1.2.3.dylib')
        self.assertEqual(dict(s.PRIVATE)['libstdc++.6.dylib'],'usr/lib/libstdc++.6.0.4.dylib')
    def test_thin(self):
        for i in range(8):
            data=lib(i)
            image=s.candidate(data)
            self.assertEqual([j for j in range(len(data)) if data[j]!=image[j]],[11])
            self.assertEqual(s.header(image,6)[0],0)
            self.assertEqual(len(data),len(image))
    def test_fat_library(self):
        for i in range(8):
            data=lib(i)
            fat=s.words(0xcafebabe,2,7,3,256,64,8,18,10,4096,len(data),12).ljust(4096,s.ZERO)+data
            self.assertEqual(s.candidate(fat),s.candidate(data))
            for broken in (fat[:4096],fat[:32]+s.words(9)+fat[36:],fat[:36]+s.words(256)+fat[40:]):
                self.assertRaises(s.Stop,s.candidate,broken)
    def test_reject_other_images(self):
        raw=lib(0)
        for data in (raw[:24],fixture(),s.candidate(raw),raw[:4]+s.words(7)+raw[8:],raw[:8]+s.words(9)+raw[12:]):
            self.assertRaises(s.Stop,s.candidate,data)


class Slots(unittest.TestCase):
    def test_sizes(self):
        inputs=s.groups(fixture())
        self.assertEqual([len(g) for g in inputs],[14,37,183])
        self.assertEqual(len(set(inputs[0]) & set(inputs[1])),5)
        for group,(key,image) in zip(inputs,CONTROLS):
            self.assertEqual(s.imports(image),[(name,num,0) for name,num,lazy in group])
            self.assertEqual(s.header(image,2)[0],0)
            self.assertEqual(image[4096:8192],bytes(4096))
            self.assertEqual(image[8192+12*len(group):8192+16*len(group)],s.words(*range(len(group))))
            pos=28
            got=[]
            for _ in range(s.struct.unpack_from(">I",image,16)[0]):
                cmd,size=s.struct.unpack_from(">II",image,pos)
                if cmd==12:got.append(s.struct.unpack_from(">III",image,pos+12))
                if cmd==5:self.assertEqual(s.struct.unpack_from(">I",image,pos+16)[0],4096+s.ENTRY)
                if cmd==11:self.assertEqual(s.struct.unpack_from(">II",image,pos+56),(8192+12*len(group),len(group)))
                pos+=size
            self.assertEqual(got,list(VERS))
            self.assertLessEqual(pos,s.ENTRY)
    def test_wrong_symbols(self):
        for first in [("_a",1,1),("_a",1,64),("_a",7,0),("_a",0,0),("_a",1,4),("",1,0),entries()[1]]:
            self.assertRaises(s.Stop,s.groups,fixture(items=[first]+entries()[1:]))
        for items in ([],entries()[1:],entries()+[("_xyz",6,0)]):
            self.assertRaises(s.Stop,s.groups,fixture(items=items))
    def test_fat_groups(self):
        b=fixture()
        fat=s.words(0xcafebabe,1,18,10,4096,len(b),12).ljust(4096,s.ZERO)+b
        self.assertEqual(s.groups(b),s.groups(fat))
    def test_corrupt(self):
        b=fixture()
        for data in (b[:-1],b[:24]+s.words(0)+b[28:],b[:-1]+b"x"):
            self.assertRaises(s.Stop,s.groups,data)
    def test_order(self):
        self.assertEqual(s.groups(fixture(items=entries()[::-1])),s.groups(fixture()))
        self.assertRaises(s.Stop,s.slot_image,s.groups(fixture())[0][::-1],VERS)
    def test_pointer_model(self):
        for (key,n),(_,image) in zip(s.SETS,CONTROLS):
            for failed in [None]+list(range(n)):
                run(image,n,failed)

import struct
def run(b,n,failed):
    pc=1536
    regs=[0]*32
    equal=False
    slots=[0 if i==failed else 0x80000000+i for i in range(n)]
    seen=[]
    output=[]
    for step in range(700):
        op=struct.unpack_from(">I",b,pc)[0]
        pc+=4
        a=(op>>16)&31
        d=(op>>21)&31
        imm=op&65535
        if op>>26==32:
            assert a==0 and imm%4==0
            k=(imm-8192)//4
            assert 0<=k<n
            seen.append(k)
            regs[d]=slots[k]
        elif op>>26==11:
            assert d==0 and imm==0
            equal=regs[a]==0
        elif op>>16==0x4182:
            if equal:pc+=imm-4
        elif op>>26==14:
            assert a==0 and imm<32768
            regs[d]=imm
        elif op==0x44000002:
            if regs[0]==4:
                assert regs[3]==1
                start=regs[4]-4096
                output.append(b[start:start+regs[5]])
            else:
                assert regs[0]==1
                assert regs[3]==(41 if failed is None else 42)
                assert output==([("S182 slots %d nonzero\n"%n).encode()] if failed is None else [])
                assert seen==list(range(n if failed is None else failed+1))
                return
        else:assert op==0x60000000
    raise AssertionError



def emulate(image,bad="",empty=None):
    # Limited big-endian model with stand-in call targets. Resolve the
    # ordinal and address from the generated executable's symbol table.
    names=s.imports(image)
    assert len(names)==183
    byaddr={0x80010000+4*i:(name.decode(),num) for i,(name,num,_) in enumerate(names)}
    mem={8192+i*4:0 if i==empty else addr for i,addr in enumerate(byaddr)}
    obj=0x91001000
    for addr,(name,num) in byaddr.items():
        if name=="__kCFSystemVersionBuildVersionKey":
            assert num==2
            mem[addr]=0 if bad=="null" else obj
    calls=[]
    out=[]
    reads=[]
    r=[0]*32
    r[1]=0x400000
    pc=1280
    eq=False
    ctr=0
    for step in range(680):
        op=struct.unpack_from(">I",image,pc)[0]
        pc+=4
        primary=op>>26
        rd=(op>>21)&31
        ra=(op>>16)&31
        u=op&65535
        base=r[ra] if ra else 0
        imm=u-65536 if u>=32768 else u
        if primary==32:
            r[rd]=mem[base+imm]
            if not calls and r[1]==0x400000:reads.append(imm)
        elif primary==11:eq=(r[ra]==imm)
        elif primary==14:r[rd]=base+imm
        elif primary==37:
            assert rd==ra==1 and imm==-128
            mem[base+imm]=r[rd]
            r[ra]=base+imm
        elif primary==36:
            assert ra==1 and imm in (64,68,80,84,88,92,96)
            mem[base+imm]=r[rd]&0xffffffff
        elif primary==15:r[rd]=(base+(imm<<16))&0xffffffff
        elif primary==24:r[ra]=r[rd]|u
        elif primary==28:
            r[ra]=r[rd]&u
            eq=r[ra]==0
        elif primary==16:
            assert op>>16 in (0x4182,0x4082) and imm%4==0
            if eq==(op>>16==0x4182):pc+=imm-4
        elif primary==18:
            assert op&3==0
            pc+=(op&0x3fffffc)-4
        elif op==0x7c033000:eq=r[3]==r[6]
        elif op==0x7d8903a6:ctr=r[12]
        elif op==0x4e800421:
            assert r[1]==0x400000-128
            name,provider=byaddr[ctr]
            assert provider==2 and r[12]==ctr
            calls.append(name)
            if name=="_CFStringGetTypeID":
                result=0 if bad=="zero" else 73
            else:
                assert r[3]==obj
                if name=="_CFGetTypeID":result=74 if bad=="wrong" else 73
                elif name=="_CFStringGetCString":
                    assert r[4]==r[1]+80 and r[5]==32
                    assert r[6]==(0x600 if b"S184 ASCII " in image[3968:4096] else 0x08000100)
                    assert all(mem[r[4]+i]==0xffffffff for i in range(0,20,4))
                    result=0x100 if bad=="false" else 1
                    data=bytearray(b"ProductBuildVersion\0")
                    if isinstance(bad,int):data[bad]^=1
                    if bad=="short":data[12:]=b"\xff"*8
                    if bad=="unterminated":data[19]=255
                    for i,w in enumerate(struct.unpack(">5I",data)):mem[r[4]+4*i]=w
                else:raise AssertionError(name)
            r[3:13]=[result]+[0xdead]*9
            ctr=0
        elif op==0x44000002:
            if r[0]==4:
                assert r[3]==1
                start=r[4]-4096
                out.append(image[start:start+r[5]])
            else:
                assert r[0]==1 and reads==list(range(8192,8192+4*(183 if empty is None else empty+1),4))
                return r[3],calls,b"".join(out)
        else:assert op==0x60000000,hex(op)
    raise AssertionError("model did not terminate")

class KeyCalls(unittest.TestCase):
    def test_success(self):
        t="_CFStringGetTypeID"
        g="_CFGetTypeID"
        v="_CFStringGetCString"
        for (mode,image),calls in zip(IMAGES,([t,g],[t,g,v],[t,g,v])):
            self.assertEqual(emulate(image),(41,calls,(s.MESSAGES[mode]+"\n").encode()))
    def test_missing_slots(self):
        for mode,image in IMAGES:
            for i in range(183):
                self.assertEqual(emulate(image,empty=i),(42,[],b""))
    def test_type_failures(self):
        for mode,image in IMAGES:
            for bad in ("zero","null","wrong"):
                status,calls,out=emulate(image,bad)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFStringGetCString",calls)
                if bad=="null":self.assertEqual(calls,["_CFStringGetTypeID"])
    def test_conversion_failures(self):
        for mode in ("ascii","utf8"):
            for bad in ("false","short","unterminated"):
                status,calls,out=emulate(dict(IMAGES)[mode],bad)
                self.assertEqual((status,out),(43,b""))
                self.assertEqual(calls[-1],"_CFStringGetCString")
    def test_all_bytes_checked(self):
        for mode in ("ascii","utf8"):
            for i in range(20):
                status,calls,out=emulate(dict(IMAGES)[mode],i)
                self.assertEqual((status,out),(43,b""))
    def test_entry(self):
        for mode,image in IMAGES:
            ncmds,table=struct.unpack_from(">II",image,16)
            self.assertLessEqual(28+table,1280)
            self.assertEqual(struct.unpack_from(">5I",image,28+table-176),(5,176,1,40,4096+1280))
            self.assertEqual(struct.unpack_from(">II",image,image.index(b"__text")+32)[0],4096+1280)
    def test_data_or_function_changed(self):
        original=s.groups(fixture())[2]
        for i,(name,provider,lazy) in enumerate(original):
            if name not in (b"_CFStringGetTypeID",b"_CFGetTypeID",b"__kCFSystemVersionBuildVersionKey",b"_CFStringGetCString"): continue
            for wrong in [(name,1,lazy),(name,2,1-lazy),(b"_absent",2,lazy)]:
                broken=original[:]
                broken[i]=wrong
                self.assertRaises(s.Stop,s.key_calls,broken,"utf8")
        self.assertRaises(s.Stop,s.key_calls,original,"other")
    def test_same_bindings(self):
        base=dict(CONTROLS)["full"]
        for mode,image in IMAGES:
            self.assertEqual(s.imports(base),s.imports(image))
            self.assertEqual(base[4096:],image[4096:])
            # The scan starts earlier, and each branch still targets exit(42).
            delta=len(s.key_calls(s.groups(fixture())[2],mode))
            for off in range(s.ENTRY,s.ENTRY+12*183,12):
                self.assertEqual(base[off:off+10],image[off-256:off-246])
                self.assertEqual(struct.unpack_from(">H",image,off-256+10)[0],
                                 struct.unpack_from(">H",base,off+10)[0]+delta)
            self.assertLessEqual(s.KEY_ENTRY+12*183+len(s.key_calls(s.groups(fixture())[2],mode))+56,s.SLOT_MESSAGE)


class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def check(self,cmd="s184 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s183",tmp+"/s183").replace("/s181",tmp+"/s181").replace("/s184",tmp+"/s184")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            (root/"s183").mkdir()
            (root/"s184").mkdir()
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name in ["value","key","ascii","utf8"]:
                if fail==name:continue
                f=root/("s183" if name=="value" else "s184")/name
                f.write_text(r"""#!/bin/bash
nm=${0##*/}
if [ "$nm" = value ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = value ]; then touch "$HOME/ran"; fi
path=/s79:/SaharaCompat07/patched
path="$HOME/s181:$path"
[ "$FAKE_LIBRARY_PATH" = "$path" ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] && [ "$FAKE_PRINT_INITIALIZERS" = 1 ] && [ -z "$FAKE_PRINT_SEGMENTS" ] || exit 43
if [ "$nm" = "$BAD" ]; then printf '%s\n' "$OUTPUT" >&2; exit "$RC"; fi
trace() {
    if [ "$nm" != "$WHICH" ] || [ "${1##*/}" != "$SKIP" ]; then echo "dyld: loaded: $1"; fi
}
trace "$0"
for f in libSystem.B.dylib libgcc_s.1.dylib libmathCommon.A.dylib; do trace "/SaharaCompat07/patched/$f"; done
trace /SaharaCompat07/patched/libncurses.5.4.dylib
trace /usr/lib/libauto.dylib
for f in CoreFoundation libobjc.A.dylib libstdc++.6.dylib libicucore.A.dylib libedit.2.dylib Security IOKit libz.1.dylib; do trace "$HOME/s181/$f"; done
case "$nm" in
    value|again) msg="S183 Boolean true OK";;
    key) msg="S184 build key is a string";;
    ascii) msg="S184 ASCII ProductBuildVersion OK";;
    utf8) msg="S184 UTF8 ProductBuildVersion OK";;
esac
if [ "$nm" != "$NOMARK" ]; then echo "$msg"; fi
if [ "$nm" = "$ZERO" ]; then exit 0; fi
exit 41
""")
                f.chmod(0o755)
            e=dict(PATH="/usr/bin:/bin",MOUNTS=mount,MRC="0",TERM="parent",HOME=tmp,
                   FAKE_LIBRARY_PATH="/SaharaCompat07/patched",FAKE_PRINT_SEGMENTS="1",
                   FAKE_SHARED_REGION="avoid",FAKE_NO_FIX_PREBINDING="1")
            e.update(env)
            r=subprocess.run(["/bin/bash","--noprofile","--norc","-c",src+"\n"+cmd+
                '\nrc=$?; echo kept=$FAKE_LIBRARY_PATH,$TERM,$FAKE_PRINT_SEGMENTS; exit "$rc"'],
                env=e,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,timeout=5)
            self.assertIn("kept="+e["FAKE_LIBRARY_PATH"]+",parent,1",r.stdout,r.stdout)
            return r
    def test_sequence(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),5)
        self.assertEqual(r.stdout.count("S183 Boolean true OK"),2)
        self.assertIn("S184 END. All five matched.",r.stdout)
        for msg in s.MESSAGES.values():self.assertIn(msg,r.stdout)
    def test_trace(self):
        for name in s.NAMES+('libSystem.B.dylib','libgcc_s.1.dylib','libmathCommon.A.dylib',
                            'libncurses.5.4.dylib','libauto.dylib','utf8'):
            r=self.check(WHICH='utf8',SKIP=name)
            self.assertIn("missing trace",r.stdout)
            self.assertIn("STOP at D.",r.stdout)
    def test_control(self):
        self.assertIn("STOP at A.",self.check(WHICH="value",SKIP="IOKit").stdout)
    def test_failures(self):
        for name,label in zip(["value","key","ascii","utf8","again"],["A","B","C","D","A2"]):
            for args in (dict(BAD=name,OUTPUT="dyld: Library not loaded: /lib",RC="133"),dict(ZERO=name),dict(NOMARK=name)):
                r=self.check(**args)
                self.assertIn("STOP at "+label+".",r.stdout)
                self.assertNotIn("S184 END.",r.stdout)
                if label!="A2":self.assertNotIn("S184 A2 ",r.stdout)
    def test_all_copies(self):
        for name in s.NAMES+("symlink",):
            self.assertIn('Missing or linked copy',self.check(fail=name).stdout)
    def test_check(self):
        self.assertEqual(self.check("s184 check").returncode,0)
    def test_commands(self):
        for c in ("s184","s184 install","s184 c extra","s184 arm","s184 bootstrap"):
            self.assertIn("Use s184 c",self.check(c).stdout)
    def test_mount(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /b",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            r=self.check(mount=m)
            self.assertIn("S184 STOP",r.stdout)
            self.assertNotIn("S184 A /",r.stdout)
    def test_mount_error(self):
        self.assertIn("Mount check failed",self.check(MRC="2").stdout)
    def test_wrong_identity(self):
        self.assertIn("Unexpected shell",self.check(pid=False).stdout)
    def test_environment(self):
        for name in ("FAKE_LIBRARY_PATH","FAKE_INSERT_LIBRARIES","FAKE_FRAMEWORK_PATH","FAKE_SHARED_REGION","FAKE_NO_FIX_PREBINDING","FAKE_IMAGE_SUFFIX","FAKE_FALLBACK_LIBRARY_PATH","FAKE_ROOT_PATH","FAKE_FALLBACK_FRAMEWORK_PATH"):
            self.assertIn("S184 STOP",self.check(**{name:"bad"}).stdout)
    def test_inputs(self):
        for key in ("link","bsm","mount")+("value","key","ascii","utf8"):
            self.assertIn("S184 STOP",self.check(fail=key).stdout)
    def test_restricted_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec "):
            self.assertNotIn(bad,raw)
