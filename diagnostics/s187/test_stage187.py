"""Python 3 offline tests on generated images. No Apple binaries needed."""
import contextlib, io, tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
import stage187 as s

def fixture():
    return s.words(0xfeedface,18,10,2,1,8,0,0,8)

def image(word=0x102114c4,vm=0x91000000,fo=512,symbol=True,sub=0,delta=0x3000,size=0x1000):
    off=fo+delta
    addr=vm+delta
    top=off+size
    sect=s.field("__text")+s.field("__TEXT")+s.words(addr,size,off,2,0,0,0x80000400,0,0)
    seg=s.words(1,124)+s.field("__TEXT")+s.words(vm,delta+size,fo,delta+size,7,5,1,0)+sect
    table=seg
    tail=b""
    if symbol:
        names=b"\0_earlier\0_other\0"
        table+=s.words(2,24,top,3,top+36,len(names))
        tail=b"".join(struct.pack(">IBBHI",idx,15,sec,0,vm+diff) for idx,sec,diff in
                     [(1,1,0x3300),(10,2,0x3b5c),(10,1,0x3b60)])+names
    b=bytearray((s.words(0xfeedface,18,sub,6,1+int(symbol),len(table),0)+table).ljust(top,b"\0")+tail)
    for d,w in [(0x33f8,0x48000101),(0x33fc,0x60000000),(0x3b5c,word)]:
        if delta<=d<delta+size:struct.pack_into(">I",b,fo+d,w)
    return bytes(b)

def fat(data):
    return s.words(0xcafebabe,1,18,10,4096,len(data),12).ljust(4096,b"\0")+data

def lib(i):
    if i<len(s.NAMES) and s.NAMES[i]==s.ICU:return fat(image(sub=10))
    return s.words(0xfeedface,18,10,6,1,8,0,0,8)+bytes(range(256))+bytes([i])
OLD=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

class Mapping(unittest.TestCase):
    def test_PC_LR(self):
        lines=s.inspect_icu(image())
        self.assertIn("S187 PC TEXT+0x3b5c file=0x3d5c word=0x102114c4 vxor",lines)
        self.assertIn("S187 LR-4 TEXT+0x33f8 file=0x35f8 word=0x48000101 no 1.75 match",lines)
        self.assertIn("S187 LR TEXT+0x33fc file=0x35fc word=0x60000000 no 1.75 match",lines)
        self.assertIn("1.75 counts agree: NO - review before use",lines)
        self.assertIn("_earlier +0x85c"," ".join(lines))
        self.assertNotIn("_other"," ".join(lines))
    def test_universal(self):
        self.assertEqual(s.candidate(fat(image(sub=10))),image())
        self.assertRaises(s.Stop,s.inspect_icu,fat(image(sub=10)))
    def test_independent_of_preferred_base(self):
        for vm in [0,0x1000,0x10000000,0xfff00000]:
            for fo in [0,256,512,0x1000]:
                for delta in [0x1000,0x2000,0x3000]:
                    lines=s.inspect_icu(image(vm=vm,fo=fo,delta=delta,size=0x4000-delta))
                    self.assertIn("S187 PC TEXT+0x3b5c file=0x%x word=0x102114c4 vxor"%(fo+0x3b5c),lines)
    def test_masks(self):
        for w,label in [(0x60000000,None),(0x10000000,"other-op4"),(0x7c0000ce,"lvx"),
                        (0x7c0001ce,"stvx"),(0x100004c4,"vxor"),(0x7c0000cf,None)]:
            self.assertEqual(s.pattern(w),label)
            self.assertIn("word=0x%08x %s"%(w,label or "no 1.75 match")," ".join(s.inspect_icu(image(w))))
    def test_like_prior_counts(self):
        b=bytearray(image(size=264229*4,fo=0,word=0x60000000))
        hits=[0x100004c4]*8+[0x7c0000ce]+[0x7c0001ce]*18
        b[0x3000:0x3000+4*len(hits)]=s.words(*hits)
        self.assertIn("1.75 counts agree: yes",s.inspect_icu(bytes(b)))
    def test_no_symbols(self):
        self.assertIn("unavailable"," ".join(s.inspect_icu(image(symbol=False))))
    def test_bad_bounds(self):
        for bad in [image()[:18],image()[:-1],image(delta=0x3800),image(size=0xb5c),
                    image(sub=10),image().replace(b"__text",b"__data")]:
            self.assertRaises(s.Stop,s.inspect_icu,bad)
        for off in (28+48,28+56+40,28+124+8,28+124+16,28+56+36):
            b=bytearray(image())
            struct.pack_into(">I",b,off,0xffffffff)
            self.assertRaises(s.Stop,s.inspect_icu,bytes(b))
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
            if rel in [row[1] for row in s.LIBS]:data=lib(42)
            for i,(leaf,source) in enumerate(s.PRIVATE):
                if rel==source:data=lib(i)
            f.write_bytes(data)
            f.chmod(0o755)
            pins.append((rel,s.digest(data)))
        for path,target in ((s.ZLIB,"libz.1.2.3.dylib"),(s.CXX,"libstdc++.6.0.4.dylib")):
            (self.root/path).symlink_to(target)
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

    def run_stage(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:s.stage()
        return out.getvalue()
    def snapshot(self):
        return {f:(f.lstat().st_mtime_ns,f.lstat().st_mode,f.read_bytes() if f.is_file() else None)
                for f in self.root.rglob("*")}
    def test_success_read_only(self):
        before=self.snapshot()
        log=self.run_stage()
        self.assertIn("S187 END.",log)
        self.assertIn("0x102114c4 vxor",log)
        self.assertEqual(before,self.snapshot())
    def test_changed_pins(self):
        for rel in ["usr/lib/"+s.ICU,"s181/"+s.ICU,"sbin/launchd","s186/c.sh","s181/IOKit"]:
            f=self.root/rel
            old=f.read_bytes()
            f.write_bytes(old+b"?")
            before=self.snapshot()
            self.assertRaises(s.Stop,self.run_stage)
            self.assertEqual(before,self.snapshot())
            f.write_bytes(old)
    def test_link(self):
        f=self.root/"s181"/s.ICU
        f.unlink()
        f.symlink_to(self.root/"usr/lib"/s.ICU)
        self.assertRaises(s.Stop,self.run_stage)
    def test_device_changed(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("disk3s1",)+self.key[1:],("disk3s1",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_stage)
    def test_input_changed_during_run(self):
        def changed(data):
            (self.root/"s181"/s.ICU).write_bytes(data+b"?")
            return ["foo"]
        with patch.object(s,"inspect_icu",side_effect=changed):
            self.assertRaises(s.Stop,self.run_stage)

if __name__=="__main__":unittest.main()
