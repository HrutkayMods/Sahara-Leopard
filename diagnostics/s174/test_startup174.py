"""Python 3 host tests. All disk fixtures live in a temporary directory."""
import contextlib
import hashlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import startup174 as s


def words(*v):
    return struct.pack(">%dI" % len(v), *v)


def image(sub=10, kind=2, deps=None):
    if deps is None:
        deps = [(14, s.LOADER), (12, s.SYSTEM)] if kind==2 else [(12,s.SYSTEM)]
    cmds = []
    for code, path in deps:
        block = path.encode("ascii")+b"\0"
        block += b"\0"*(-len(block)%4)
        cmds.append(words(code,24+len(block),24,0,0,0)+block)
    body = b"".join(cmds)
    return words(0xfeedface,18,sub,kind,len(cmds),len(body),0)+body


def fat(data, sub=10):
    return words(0xcafebabe,1,18,sub,28,len(data),2)+data


def program(deps=s.CTL,desc=(256,513,768,1025,1280,1537),flags=128,idx=1,typ=1):
    body=image(deps=[(14,s.LOADER)]+[(12,k) for k in deps])[28:]
    size=len(body)+104
    off=28+size
    count=len(desc)
    names=b"\0_execve\0"
    sym=words(2,24,off,count,off+count*12,len(names))
    dysym=words(11,80,0,0,0,0,0,count,*([0]*12))
    records=b"".join(struct.pack(">IBBHI",idx,typ,0,d,0) for d in desc)
    return words(0xfeedface,18,10,2,len(deps)+3,size,flags)+body+sym+dysym+records+names

def control():
    return program((s.BSM,s.GCC,s.SYSTEM),[257]*2+[513]*2+[768]*6+[769]*202)

class Inputs(unittest.TestCase):
    def test_ordinal_and_totals(self):
        for data in (program(),fat(program())):
            total,rows,marks=s.inventory(data,s.CTL)
            self.assertEqual(total,6)
            self.assertEqual([rows[k] for k in s.CTL],[[1,0,0,0],[0,1,0,0]]*3)
            self.assertEqual(marks,["_execve"])

    def test_weak_and_other(self):
        n,rows,marks=s.inventory(program(desc=(320,321,322)),s.CTL)
        self.assertEqual(rows[s.CTL[0]],[1,1,1,3])
        self.assertEqual(n,3)
        self.assertEqual(rows[s.CTL[-1]],[0,0,0,0])

    def test_special(self):
        n,rows,_=s.inventory(program(desc=(0,254<<8,255<<8)),s.CTL)
        self.assertEqual([rows[k] for k in s.SPECIAL],[[1,0,0,0]]*3)

    def test_unexpected_ordinal(self):
        self.assertRaises(s.Stop,s.inventory,program(desc=[7<<8]),s.CTL)

    def test_library_order(self):
        self.assertRaises(s.Stop,s.inventory,program(s.CTL[::-1]),s.CTL)

    def test_bad_headers(self):
        for data in (fat(program(),9),program(flags=0),program(flags=384),image(kind=6),b""):
            self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_bad_symbols(self):
        for data in (program(idx=100),program(typ=15),program()[:-1],program()[:-1]+b"x"):
            self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_missing_tables(self):
        data=image(deps=[(14,s.LOADER)]+[(12,k) for k in s.CTL])
        self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_no_raw_names(self):
        data=program().replace(b"_execve",b"private")
        self.assertEqual(s.inventory(data,s.CTL)[2],[])

    def test_source_pin_and_no_switch(self):
        folder=Path(__file__).resolve().parent
        sh=(folder/"stage174.sh").read_text()
        self.assertIn(hashlib.sha256((folder/"startup174.py").read_bytes()).hexdigest(),sh)
        self.assertNotIn("/usr/bin/sudo",sh)
        self.assertNotIn("arm|restore",sh)

    def test_wrong_mount(self):
        mounts="/dev/disk0s2 on / (hfs, local)\n/dev/disk0s4 on "+s.ROOT+" (hfs, local)"
        self.assertRaises(s.Stop,s.identify,mounts,[])
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")


class Fixture(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.dev=self.root.stat().st_dev
        for name,h in s.PINS:
            self.put(name,b"sample")
        self.put("sbin/launchd.original",fat(control()))
        self.put("bin/bash",image(0,2))
        self.put("bin/sh",image(10,2))
        refs=[]
        for index,(a,b) in enumerate(((1,4),(4,26),(0,1),(0,1),(0,0),(9,137)),1):
            refs.extend([index*256]*a+[index*256+1]*b)
        self.put("bin/launchctl",fat(program(desc=refs)))
        paths=(s.GCC,s.SYSTEM,s.CTL[0],s.CTL[1],s.BSM,s.MATH,
               "/usr/lib/libobjc.A.dylib","/usr/lib/libz.1.dylib","/usr/lib/libextra.dylib")
        gaps=[]
        for dep,ids in zip(s.CTL,[(0,1,3,4),(0,1,5,6,7),(0,1,8),(0,1,2,3)]):
            data=fat(image(10,6,[(12,paths[i]) for i in ids]))
            self.put(dep[1:],data)
            gaps.append((len(ids),s.digest(data)))
        self.put("SaharaCompat07/patched/libSystem.B.dylib",image(0,6))
        self.put(s.GCC[1:],image(9,6))
        self.put("s79/libbsm.dylib",image(0,6))
        pins=tuple((name,s.digest((self.root/name).read_bytes())) for name,h in s.PINS)
        self.key=("disk2s3","FireWire",self.dev,1)
        guard=patch.multiple(s,ROOT=str(self.root),PINS=pins,GAP_PINS=tuple(gaps))
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)

    def put(self,name,body):
        f=self.root/name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(body)
        f.chmod(0o755)
        return f

    def snapshot(self):
        return {str(p): (p.stat().st_mtime_ns,p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}

    def run_scan(self):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            s.scan()
        return buf.getvalue()

    def test_read_only(self):
        before=self.snapshot()
        result=self.run_scan()
        self.assertEqual(self.snapshot(),before)
        self.assertIn("S174 CHECK COMPLETE.",result)
        self.assertIn("launchd 212, launchctl 183, four groups 37",result)
        self.assertIn("/bin/launchctl  executable subtype=10",result)
        self.assertIn("libextra.dylib  unresolved, outside fixed list",result)
        self.assertEqual(result.count("Total unique regular/re-export names"),4)
        self.assertIn("none listed 6  CoreFoundation, IOKit, Security, libedit.2.dylib, libobjc.A.dylib, libz.1.dylib",result)

    def test_relative_alias(self):
        self.put("usr/lib/libz.1.2.3.dylib",image(0,6))
        (self.root/s.ZLIB).symlink_to("libz.1.2.3.dylib")
        self.assertIn("alias libz.1.2.3.dylib subtype 0",self.run_scan())

    def test_absolute_alias_on_spare(self):
        self.put("usr/lib/libstdc++.6.0.4.dylib",fat(image(10,6)))
        (self.root/s.CXX).symlink_to("/usr/lib/libstdc++.6.0.4.dylib")
        label,sub,req,h=s.candidate(s.CXX,self.dev,{},{})
        self.assertEqual(sub,10)
        self.assertIn("libstdc++.6.0.4",label)

    def test_dot_alias(self):
        self.put("usr/lib/libz.1.2.dylib",image(9,6))
        (self.root/s.ZLIB).symlink_to("./libz.1.2.dylib")
        self.assertEqual(s.candidate(s.ZLIB,self.dev,{},{} )[1],9)

    def test_alias_restricted(self):
        link=self.root/s.ZLIB
        for target in ["../libz.1.2.dylib","libstdc++.6.0.4.dylib","/tmp/libz.1.2.dylib",
                       "libz.1.2.dylib\n","libz.1.dylib","/usr/lib/../../etc/test","subdir/libz.1.2.dylib"]:
            link.symlink_to(target)
            with patch.object(s,"read_local",side_effect=AssertionError):
                self.assertIsNone(s.candidate(s.ZLIB,self.dev,{},{})[1])
            link.unlink()

    def test_alias_second_hop(self):
        (self.root/s.ZLIB).symlink_to("libz.1.2.3.dylib")
        (self.root/"usr/lib/libz.1.2.3.dylib").symlink_to("libz.1.2.4.dylib")
        self.put("usr/lib/libz.1.2.4.dylib",image(0,6))
        self.assertIsNone(s.candidate(s.ZLIB,self.dev,{},{})[1])

    def test_missing_alias_target(self):
        (self.root/s.ZLIB).symlink_to("libz.1.2.3.dylib")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(s.inspect_node(("/"+s.ZLIB).encode(),self.dev,{},{} )[0],"unresolved")

    def test_alias_changed(self):
        link=self.root/s.ZLIB
        link.symlink_to("libz.1.2.3.dylib")
        saved={}
        s.read_alias(s.ZLIB,self.dev,saved)
        link.unlink()
        link.symlink_to("libz.1.2.4.dylib")
        self.assertRaises(s.Stop,s.read_alias,s.ZLIB,self.dev,saved)

    def test_cycle_and_reexport(self):
        a,b,c,d=map(str.encode,[s.GCC,s.SYSTEM,s.MATH,s.BSM])
        cache={a:("listed",[(12,b),(12,b),(0x80000018,d)]),
               b:("listed",[(0x8000001f,c)]),c:("none listed",[(12,a)])}
        with patch.object(s,"inspect_node",side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            result=s.walk([a],self.dev,{},{},cache)
        self.assertEqual(len(result["listed"]),2)
        self.assertEqual(len(result["none listed"]),1)
        self.assertEqual(len(result["unresolved"]),0)

    def test_preferred_overlay(self):
        self.put(s.SYSTEM[1:],image(10,6,[(12,s.GCC)]))
        with contextlib.redirect_stdout(io.StringIO()):
            verdict,req=s.inspect_node(s.SYSTEM.encode(),self.dev,{},{})
        self.assertEqual((verdict,req),("listed",[(12,s.SYSTEM.encode())]))

    def test_unknown_request_limit(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.walk,[str(i).encode() for i in range(97)],self.dev,{},{},{})

    def test_gap_hash(self):
        for path in s.CTL[:4]:
            f=self.root/path[1:]
            data=f.read_bytes()
            f.write_bytes(data+b"extra")
            self.assertRaises(s.Stop,self.run_scan)
            f.write_bytes(data)

    def test_bad_gap_count(self):
        f=self.root/s.CTL[0][1:]
        with patch.object(s,"GAP_PINS",((5,s.digest(f.read_bytes())),)+s.GAP_PINS[1:]):
            self.assertRaises(s.Stop,self.run_scan)

    def test_unlisted(self):
        with patch.object(s,"candidate",side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(s.inspect_node(b"/usr/lib/../../tmp/x",self.dev,{},{})[0],"unresolved")
            self.assertEqual(s.inspect_node(b"/usr/lib/libextra.dylib",self.dev,{},{})[0],"unresolved")

    def test_bad_name(self):
        self.assertNotIn("private",s.display(b"/private/abc"))
        self.assertNotIn("private",s.display(b"/usr/lib/liba.dylib\nprivate"))

    def test_wrong_program_totals(self):
        with patch.object(s,"EXPECTED",()):
            self.assertRaises(s.Stop,self.run_scan)

    def test_symlink_candidate(self):
        path=self.root/s.GCC[1:]
        path.unlink()
        path.symlink_to("other")
        self.assertIn("skipped link",self.run_scan())

    def test_symbol_selection(self):
        details=[(s.CTL[1],name.encode(),0) for name in s.VERSION]
        details.extend([(s.CTL[2],b"_readline",1),(s.CTL[1],b"_bad\nname",0)])
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            s.summary(details)
        self.assertIn("5 of 5",buf.getvalue())
        self.assertIn("groups: yes",buf.getvalue())
        self.assertNotIn("_bad",buf.getvalue())

    def test_table_names(self):
        details=[]
        s.inventory(program(),s.CTL,details)
        self.assertEqual(details,[(k,b"_execve",i%2) for i,k in enumerate(s.CTL)])

    def test_missing_library(self):
        (self.root/s.CTL[2][1:]).unlink()
        self.assertRaises(s.Stop,self.run_scan)

    def test_leftovers(self):
        for rel in s.ABSENT:
            p=self.put(rel,b"extra")
            self.assertRaises(s.Stop,self.run_scan)
            p.unlink()

    def test_altered_inputs(self):
        for name,h in s.PINS:
            path=self.root/name
            blob=path.read_bytes()
            path.write_bytes(b"altered")
            self.assertRaises(s.Stop,self.run_scan)
            path.write_bytes(blob)

    def test_hard_link(self):
        (self.root/"extra").hardlink_to(self.root/"sbin/launchd")
        self.assertRaises(s.Stop,self.run_scan)

    def test_missing_program(self):
        (self.root/"bin/sh").unlink()
        self.assertRaises(s.Stop,self.run_scan)

    def test_linked_program(self):
        path=self.root/"bin/launchctl"
        path.unlink()
        path.symlink_to("bash")
        self.assertRaises(s.Stop,self.run_scan)

    def test_linked_library(self):
        f=self.root/s.CTL[0][1:]
        f.unlink()
        f.symlink_to(self.root/s.CTL[1][1:])
        self.assertRaises(s.Stop,self.run_scan)

    def test_malformed_library(self):
        self.put(s.CTL[0][1:],b"bad")
        self.assertRaises(s.Stop,self.run_scan)

    def test_library_changed(self):
        def change(rel,dev):
            data,sig=real(rel,dev)
            if rel==s.CTL[1][1:]:
                self.put(s.CTL[0][1:],b"changed")
            return data,sig
        real=s.read_local
        with patch.object(s,"read_local",side_effect=change):
            self.assertRaises(s.Stop,self.run_scan)

    def test_bad_control(self):
        with patch.object(s,"inventory",return_value=(0,dict((k,[0]*4) for k in (s.BSM,s.GCC,s.SYSTEM)+s.SPECIAL),[])):
            self.assertRaises(s.Stop,self.run_scan)

    def test_changed_disk(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("different",)+self.key[1:],("different",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_scan)
