"""Python 3 host tests. All disk fixtures live in a temporary directory."""
import contextlib
import hashlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import startup177 as s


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
        sh=(folder/"stage177.sh").read_text()
        self.assertIn(hashlib.sha256((folder/"startup177.py").read_bytes()).hexdigest(),sh)
        self.assertNotIn("/usr/bin/sudo",sh)
        self.assertNotIn("arm|restore",sh)

    def test_wrong_mount(self):
        mounts="/dev/disk0s2 on / (hfs, local)\n/dev/disk0s4 on "+s.ROOT+" (hfs, local)"
        self.assertRaises(s.Stop,s.identify,mounts,[])
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")


def data(words,init=None,entry=0,flavor=1):
    code=struct.pack(">"+len(words)*"I",*words)
    count=1+int(init is not None)
    off=28+56+68*count+176
    base=4096+off
    body=code+(struct.pack(">I",base+init) if init is not None else b"")
    length=off+len(body)
    head=struct.pack(">7I",0xfeedface,18,10,2,2,off-28,0)
    seg=struct.pack(">2I16s8I",1,56+68*count,b"__TEXT",4096,length,0,length,7,5,count,0)
    sect=struct.pack(">16s16s9I",b"__text",b"__TEXT",base,len(code),off,2,0,0,0x80000400,0,0)
    if count>1:
        sect+=struct.pack(">16s16s9I",b"__mod_init_func",b"__TEXT",base+len(code),4,off+len(code),2,0,0,9,0,0)
    thread=struct.pack(">5I",5,176,flavor,40,base+entry).ljust(176,b"\0")
    return head+seg+sect+thread+body

RET=0x4e800020
XOR=0x100004c4
LOAD=0x7c0000ce
STORE=0x7c0001ce

def visit(*words):
    return s.code_scan(data(words,0),2)[8]

class Paths(unittest.TestCase):
    def test_registers(self):
        self.assertEqual(visit(0x13fffcc4,0x7ffff8ce,0x7ffff9ce,0x10000000,RET),(5,(1,1,1,1),0,0))
    def test_skip(self):
        self.assertEqual(visit(0x48000008,XOR,RET),(2,(0,0,0,0),0,0))
    def test_call(self):
        self.assertEqual(visit(0x4800000d,STORE,RET,LOAD,RET),(5,(0,1,1,0),0,0))
    def test_conditional(self):
        self.assertEqual(visit(0x4182000c,XOR,RET,LOAD,RET)[1],(1,1,0,0))
    def test_unconditional_bc(self):
        self.assertEqual(visit(0x42800008,XOR,RET)[1],(0,0,0,0))
    def test_negative_loop(self):
        self.assertEqual(visit(XOR,0x4bfffffc,STORE),(2,(1,0,0,0),0,0))
    def test_conditional_loop(self):
        self.assertEqual(visit(LOAD,0x4082fffc,RET),(3,(0,1,0,0),0,0))
    def test_external_call(self):
        self.assertEqual(visit(0x48000043,XOR,RET),(3,(1,0,0,0),1,0))
    def test_indirect(self):
        self.assertEqual(visit(0x4e800420,LOAD),(1,(0,0,0,0),0,1))
        self.assertEqual(visit(0x4e800421,STORE,RET),(3,(0,0,1,0),0,1))
    def test_stops(self):
        for w in [0,0x7fe00008,RET]:
            self.assertEqual(visit(w,XOR)[0],1)
    def test_syscall(self):
        self.assertEqual(visit(0x44000002,RET,STORE,RET)[1],(0,0,1,0))
    def test_outside(self):
        self.assertEqual(s.code_scan(data([RET],24),2)[6:8],(1,1))
    def test_unused(self):
        r=s.code_scan(data([RET,XOR,LOAD,STORE],0),2)
        self.assertEqual(r[2:6],(1,1,1,0))
        self.assertEqual(r[8][1],(0,0,0,0))
    def test_invalid(self):
        self.assertRaises(s.Stop,s.code_scan,data([RET])[:-1],2)
    def test_bad_init(self):
        self.assertRaises(s.Stop,s.code_scan,data([RET],1),2)
    def test_noncode(self):
        self.assertEqual(s.code_scan(data([RET])+words(XOR),2)[2:6],(0,0,0,0))
    def test_providers(self):
        self.assertEqual(s.match([(s.BSM,b"a",1),(s.GCC,b"a",1),(s.GCC,b"b",0)],s.GCC,{b"a"}),(1,2))

def fixture(blob,sub=10,library=False):
    # Combine fake imports and a synthetic text section in one slice.
    n,total=struct.unpack_from(">2I",blob,16)
    basic=bytearray(data([XOR,RET],0))
    size=struct.unpack_from(">I",basic,20)[0]
    commands=bytearray(blob[28:28+total])
    symbols=bytearray(blob[28+total:])
    offset=28+size+total
    struct.pack_into(">7I",basic,0,0xfeedface,18,sub,6 if library else 2,n+2,size+total,128)
    struct.pack_into(">I",basic,28+28,offset+len(symbols)+12)
    struct.pack_into(">I",basic,28+36,offset+len(symbols)+12)
    for i in (0,1):
        where=28+56+i*68
        struct.pack_into(">3I",basic,where+32,4096+offset+i*8,8-i*4,offset+i*8)
    struct.pack_into(">I",basic,28+size-160,4096+offset)
    struct.pack_into(">I",basic,28+size+8,4096+offset)
    sym=total-104
    struct.pack_into(">I",commands,sym+8,offset+12)
    struct.pack_into(">I",commands,sym+16,offset+24)
    if library:
        struct.pack_into(">4I",commands,sym+40,0,1,1,0)
        symbols[4:6]=bytes([15,1])
    else:
        struct.pack_into(">I",commands,sym+16,offset+12+12*struct.unpack_from(">I",commands,sym+12)[0])
    return bytes(basic[:28+size]+commands+basic[28+size:]+symbols)

def multi(kind=6,count=5):
    off=28+56+68*3
    base=4096+off
    payload=words(XOR,RET,0x4bfffff8,LOAD,RET)+words(*[base+8]*count)
    length=off+len(payload)
    header=words(0xfeedface,18,10,kind,1,off-28,0)
    seg=struct.pack(">2I16s8I",1,off-28,b"__TEXT",4096,length,0,length,7,5,3,0)
    def sec(name,delta,sz,flags):
        return struct.pack(">16s16s9I",name,b"__TEXT",base+delta,sz,off+delta,2,0,0,flags,0,0)
    return (header+seg+sec(b"__text",0,8,0x80000400)+sec(b"__StaticInit",8,12,0)+
            sec(b"__mod_init_func",20,4*count,9)+payload)

class Regions(unittest.TestCase):
    def test_cross_section(self):
        reg,roots=s.sections(multi(),6)
        self.assertEqual(len(roots),5)
        self.assertEqual(s.locate(reg,roots[0])[0],"__StaticInit")
        self.assertEqual(s.trace(reg,roots),(3,(1,0,0,0),0,0))
    def test_secondary(self):
        reg,roots=s.sections(fat(multi()),6)
        self.assertEqual(s.trace(reg,[roots[0]+4]),(2,(0,1,0,0),0,0))
    def test_outside(self):
        reg,roots=s.sections(multi(),6)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(s.describe("test",reg,[0,roots[0],roots[1]+1]),1)
    def test_unknown_section(self):
        reg,roots=s.sections(multi().replace(b"__StaticInit",b"__OtherStuff"),6)
        self.assertIsNone(s.locate(reg,roots[0]))
    def test_not_executable(self):
        b=bytearray(multi())
        struct.pack_into(">I",b,28+44,1)
        self.assertRaises(s.Stop,s.sections,b,6)
    def test_no_overlap(self):
        b=bytearray(multi())
        start=28+56+68*3
        struct.pack_into(">3I",b,28+56+68+32,4096+start,12,start)
        self.assertRaises(s.Stop,s.sections,b,6)
    def test_too_many(self):
        self.assertRaises(s.Stop,s.sections,multi(count=1025),6)
    def test_empty(self):
        self.assertEqual(s.trace([],[]),(0,(0,0,0,0),0,0))
    def test_cf_selection(self):
        b=bytearray(fixture(program(deps=(),desc=(256,)),0,True))
        reg,roots=s.sections(b,6)
        struct.pack_into(">I",b,len(b)-len(b"\0_execve\0")-4,roots[0])
        with patch.object(s,"CF_NAMES",("_execve","_other")):
            self.assertEqual(s.selected_cf(bytes(b),reg),{"_execve":roots[0]})
    def test_cf_outside(self):
        b=fixture(program(deps=(),desc=(256,)),0,True)
        with patch.object(s,"CF_NAMES",("_execve",)):
            self.assertEqual(s.selected_cf(b,s.sections(b,6)[0]),{})

class Fixture(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.dev=self.root.stat().st_dev
        for name,h in s.PINS:
            self.put(name,b"sample")
        desc=[]
        for i,(a,b,c,d) in enumerate(s.EXPECTED,1):
            desc.extend([256*i]*a+[256*i+1]*b)
        self.put("sbin/launchd.original",fat(fixture(control())))
        self.put("bin/launchctl",fixture(program(desc=desc)))
        self.put("bin/sh",fixture(program()))
        self.put("bin/bash",fixture(program(),0))
        self.put("usr/lib/dyld",multi(7,4))
        libraries=[]
        for path,rel,sub,h in s.LIBS:
            fake=fixture(program(deps=(),desc=(256,)),sub,True)
            if path=="/"+s.CXX:
                fake=multi()
            self.put(rel,fake)
            if path[1:] in s.ALIASES:
                (self.root/path[1:]).symlink_to(Path(rel).name)
            libraries.append((path,rel,sub,s.digest(fake)))
        prog=tuple((rel,(row[0],2,1,0,0,0)) for rel,row in s.PROGRAMS)
        pins=tuple((name,s.digest((self.root/name).read_bytes())) for name,h in s.PINS)
        self.key=("disk2s3","FireWire",self.dev,1)
        guard=patch.multiple(s,ROOT=str(self.root),PINS=pins,LIBS=tuple(libraries),PROGRAMS=prog)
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
        self.assertIn("S177 CHECK COMPLETE.",result)
        self.assertIn("All 183 launchctl names matched",result)
        self.assertIn("Library initializers modeled 7 of 7",result)
        self.assertIn("C++ slot 5",result)

    def test_changed_alias(self):
        q=self.root/s.ZLIB
        q.unlink()
        q.symlink_to("/tmp/libz.1.2.3.dylib")
        self.assertRaises(s.Stop,self.run_scan)

    def test_changed_lib(self):
        for path,rel,sub,h in s.LIBS:
            f=self.root/rel
            b=f.read_bytes()
            f.write_bytes(b+b"X")
            self.assertRaises(s.Stop,self.run_scan)
            f.write_bytes(b)

    def test_indirect_alias(self):
        q=self.root/"usr/lib/libz.1.2.3.dylib"
        q.rename(self.root/"other")
        q.symlink_to(self.root/"other")
        self.assertRaises(s.Stop,self.run_scan)

    def test_missing_lib(self):
        (self.root/s.LIBS[4][1]).unlink()
        self.assertRaises(s.Stop,self.run_scan)
    
    def test_incomplete_manifest(self):
        with patch.object(s,"LIBS",s.LIBS[:-1]):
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

    def test_changed_disk(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("different",)+self.key[1:],("different",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_scan)

class Dispatch(unittest.TestCase):
    def setUp(self):
        self.reg=[("__text",4096,words(RET,RET,RET))]
        self.strings=[(100,b"remove\0bootstrap\0list\0Bootstrap launchd\0")]
        self.row=[100,4096,122,107,4100,122,117,4104,122]
    def find(self):
        return s.command_rows(self.strings,[(2048,words(*self.row))],self.reg)
    def test_table(self):
        self.assertEqual(self.find(),[4100])
    def test_bad_description(self):
        self.row[5]=117
        self.assertEqual(self.find(),[])
    def test_no_neighbor(self):
        self.row[0]=107
        self.assertEqual(self.find(),[])
    def test_unaligned_handler(self):
        self.row[4]+=1
        self.assertEqual(self.find(),[])
    def test_noncode_handler(self):
        self.row[4]=5000
        self.assertEqual(self.find(),[])
    def test_double(self):
        self.row*=2
        self.assertEqual(self.find(),[4100,4100])
    def test_partial(self):
        self.row.pop()
        self.assertEqual(self.find(),[])
    def test_overlapping(self):
        self.assertEqual(s.overlap([{1,2,3},{2,3},{3,4},set()]),[2,1,1,0])
    def test_disjoint(self):
        self.assertEqual(s.overlap([{1},{2},{3},{4}]),[4,0,0,0])
    def test_skip_calls(self):
        reg=[("__text",0,words(0x4800000d,STORE,RET,LOAD,RET))]
        sites=set()
        self.assertEqual(s.trace(reg,[0],sites=sites,follow_calls=False)[1],(0,0,1,0))
        self.assertEqual(sites,{4})
        s.trace(reg,[0],sites=sites)
        self.assertEqual(sites,{4,12})
    def test_cut(self):
        reg=[("__text",0,words(XOR,0x48000043,RET))]
        edges=set()
        s.trace(reg,[0],edges=edges,cut=True)
        self.assertEqual(edges,set())
        s.trace(reg,[0],edges=edges)
        self.assertEqual(edges,{64})
    def test_mixed(self):
        reg=[("__text",0,words(0x4182000c,XOR,RET,0x48000043,RET))]
        edges=set()
        s.trace(reg,[0],edges=edges,cut=True)
        self.assertEqual(edges,{64})
    def test_cf_text(self):
        buf=io.StringIO()
        with patch.object(s,"selected_cf",return_value=dict(zip(s.CF_NAMES,[0,4,0,0]))),contextlib.redirect_stdout(buf):
            s.cf_report(None,[("__text",0,words(XOR,RET))])
        self.assertIn("Distinct CF hits 1. Seen from exactly 1/2/3/4 roots: 0/0/1/0.",buf.getvalue())
    def test_stub_call(self):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            reached=s.report_root("test",[("__text",0,words(0x48000043,RET))],0,{64:b"_execl",128:b"_fork"})
        self.assertEqual(reached,{b"_execl"})
        self.assertNotIn("_fork",buf.getvalue())

def dispatch_image(first=0,idx=0,stride=4):
    off=28+56+4*68+176+104
    base=4096+off
    names=b"remove\0bootstrap\0list\0Bootstrap launchd\0"
    labels=base+16
    rows=words(labels,base,labels+22,labels+7,base+4,labels+22,labels+17,base+8,labels+22)
    code=words(RET,0x48000008,RET,0)
    body=code+names+rows
    length=off+len(body)
    head=words(0xfeedface,18,10,2,4,off-28,128)
    seg=struct.pack(">2I16s8I",1,56+68*4,b"__TEXT",4096,length,0,length,7,5,4,0)
    def sec(name,delta,sz,flags,r1=0,r2=0):
        return struct.pack(">16s16s9I",name,b"__TEXT",base+delta,sz,off+delta,2,0,0,flags,r1,r2)
    sc=(sec(b"__text",0,12,0)+sec(b"__stubs",12,4,8,first,stride)+
        sec(b"__cstring",16,len(names),2)+sec(b"__const",16+len(names),len(rows),0))
    thread=words(5,176,1,40,base).ljust(176,b"\0")
    string=b"\0_execl\0"
    sym=words(2,24,length+4,1,length+16,len(string))
    dyn=words(11,80,0,0,0,0,0,1,*([0]*6+[length,1]+[0]*4))
    return head+seg+sc+thread+sym+dyn+body+words(idx,1,0x01000101,0)+string

class FullDispatch(unittest.TestCase):
    def test_handler(self):
        b=fat(dispatch_image())
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            s.programs(b,True)
        self.assertIn("bootstrap command table matches 1",buf.getvalue())
        self.assertIn("Selected names: _execl.",buf.getvalue())
    def test_bad_stride(self):
        self.assertRaises(s.Stop,s.programs,dispatch_image(stride=0),True)
    def test_first(self):
        self.assertRaises(s.Stop,s.programs,dispatch_image(first=2),True)
    def test_index(self):
        self.assertRaises(s.Stop,s.programs,dispatch_image(idx=1),True)
