"""Host-only Python 3 tests. All fixtures are synthetic."""
from pathlib import Path
import os,struct,tempfile,unittest
from unittest.mock import patch
import startup147 as s

def pack(*args):
    return struct.pack(">%dI"%len(args),*args)

def req(op,name):
    start=12 if op==14 else 24
    raw=name.encode('ascii')+b'\0'
    raw=raw.ljust((len(raw)+3)&~3,b'\0')
    return pack(op,start+len(raw),start)+bytes(start-12)+raw

def sample(spec=s.IMAGES[0],ordinal=1,flags=0x85,desc=1,t=1,idx=1,weak=False):
    label,path,digest,kind,sub,deps=spec
    cmds=[req(14,s.LOADER)] if kind==2 else []
    code=0x8000001f if label=="libSystem" else 12
    if weak:code=0x80000018
    cmds.extend(req(code,name) for name in deps)
    strings=b'\0_demo\0'
    entries=struct.pack('>IBBHI',1,15,1,0,32)
    if deps:entries+=struct.pack('>IBBHI',idx,t,0,ordinal*256+desc,0)
    n=len(entries)//12
    offset=28+sum(map(len,cmds))+104
    cmds.extend([pack(2,24,offset,n,offset+len(entries),len(strings)),
                 pack(11,80,0,0,0,1,1,n-1,*([0]*12))])
    return pack(0xfeedface,18,sub,kind,len(cmds),offset-28,flags)+b''.join(cmds)+entries+strings

class ImportCheck(unittest.TestCase):
    def test_leopard_provider_lookup(self):
        # Regression for the 1.46 comparison failure on the G4.
        import ast,inspect
        tree=ast.parse(inspect.getsource(s.compare))
        self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr=="index"
                             for n in ast.walk(tree)))
        self.assertEqual(s.PROVIDERS,{s.BSM:1,s.GCC:2,s.SYSTEM:3,s.MATH:4})
    def test_empty_consumer(self):
        rows=[(set(),[]) for spec in s.IMAGES]
        result=s.compare(rows)
        self.assertEqual(len(result),7)
        self.assertTrue(all(row[2:]==(0,0,0) for row in result))
    def test_full_set(self):
        rows=[s.read_names(sample(spec),spec) for spec in s.IMAGES]
        self.assertEqual(s.compare(rows),[
            ('launchd','libbsm',0,1,0),('launchd','libgcc',0,0,0),
            ('launchd','libSystem',0,0,0),('libbsm','libgcc',0,1,0),
            ('libbsm','libSystem',0,0,0),('libgcc','libSystem',0,1,0),
            ('libSystem','libmathCommon',0,1,0)])
    def test_same_name_wrong_library(self):
        rows=[s.read_names(sample(spec),spec) for spec in s.IMAGES]
        rows[1][0].clear()
        self.assertEqual(s.compare(rows)[0][-1],1)
    def test_nonlazy(self):
        self.assertEqual(s.read_names(sample(ordinal=3,desc=0),s.IMAGES[0])[1],[(s.SYSTEM,b'_demo',0)])
    def test_ordinal(self):
        for index in [0,4,254,255]:
            self.assertRaises(s.Stop,s.read_names,sample(ordinal=index),s.IMAGES[0])
    def test_reference_flags(self):
        for value in [2,64,128]:
            self.assertRaises(s.Stop,s.read_names,sample(desc=value),s.IMAGES[0])
    def test_namespace(self):
        for flags in [0,0x180]:
            self.assertRaises(s.Stop,s.read_names,sample(flags=flags),s.IMAGES[0])
    def test_unexpected_entry(self):
        self.assertRaises(s.Stop,s.read_names,sample(t=15),s.IMAGES[0])
    def test_unexpected_command(self):
        self.assertRaises(s.Stop,s.read_names,sample(weak=True),s.IMAGES[0])
    def test_wrong_order(self):
        spec=s.IMAGES[0]
        self.assertRaises(s.Stop,s.read_names,sample(spec[:-1]+(spec[-1][::-1],)),spec)
    def test_wrong_subtype(self):
        b=sample()
        self.assertRaises(s.Stop,s.read_names,b[:8]+pack(0)+b[12:],s.IMAGES[0])
    def test_string_bounds(self):
        for i in [0,6,7,65535]:
            self.assertRaises(s.Stop,s.read_names,sample(idx=i),s.IMAGES[0])
        self.assertRaises(s.Stop,s.read_names,sample()[:-1]+b'!',s.IMAGES[0])
    def test_partition(self):
        b=sample()
        off=b.index(pack(11,80))+24
        self.assertRaises(s.Stop,s.read_names,b[:off]+pack(0)+b[off+4:],s.IMAGES[0])
    def test_truncated(self):
        b=sample()
        for n in (0,26,42,len(b)-1):
            self.assertRaises(s.Stop,s.read_names,b[:n],s.IMAGES[0])
    def test_wrapper(self):
        b=sample()
        fat=pack(0xcafebabe,1,18,10,28,len(b),2)+b
        self.assertEqual(s.read_names(fat,s.IMAGES[0]),s.read_names(b,s.IMAGES[0]))
        self.assertRaises(s.Stop,s.read_names,fat[:12]+pack(0)+fat[16:],s.IMAGES[0])
    def test_incomplete(self):
        self.assertRaises(s.Stop,s.compare,[])
    def test_missing_table(self):
        b=sample()
        for op,length in [(2,24),(11,80)]:
            self.assertRaises(s.Stop,s.read_names,b.replace(pack(op,length),pack(99,length)),s.IMAGES[0])

class Linkage(unittest.TestCase):
    def check(self,ind=(),regions=None,rel=(),lazy=1):
        b=sample(desc=lazy)
        entries=s.read_names(b,s.IMAGES[0])[1]
        b+=b'\0'*(-len(b)%4)
        start=len(b)
        b+=pack(*ind)
        pos=len(b)
        for word in rel:
            b+=pack(16,word)
        return s.inspect_links(b,entries,regions or {},(start,len(ind),pos,len(rel)))
    def test_lazy_pair(self):
        self.assertEqual(self.check((1,1),{8:(0,1),7:(1,1)}),(1,0,0,0))
    def test_plain_pointer_with_local(self):
        self.assertEqual(self.check((0x80000000,1),{6:(0,2)},lazy=0),(0,1,0,0))
    def test_relocation_only(self):
        self.assertEqual(self.check(rel=(0x150,),lazy=0),(0,0,1,1))
    def test_overlap(self):
        self.assertEqual(self.check((1,1),{8:(0,1),7:(1,1)},(0x150,)),(1,0,1,0))
    def test_wrong_stub(self):
        self.assertRaises(s.Stop,self.check,(1,0),{8:(0,1),7:(1,1)})
    def test_bad_index(self):
        self.assertRaises(s.Stop,self.check,(2,2),{8:(0,1),7:(1,1)})
    def test_bad_indirect_ranges(self):
        for regions in ({8:(1,1),7:(0,0)},{6:(0,3)},{8:(0,1),7:(0,1)},{}):
            self.assertRaises(s.Stop,self.check,(1,1),regions)
    def test_wrong_ref_type(self):
        self.assertRaises(s.Stop,self.check,(1,),{6:(0,1)})
    def test_relocation_shape(self):
        for word in (0x140,0x250):
            self.assertRaises(s.Stop,self.check,rel=(word,),lazy=0)
    def test_missing_reference(self):
        for kind in (0,1):
            self.assertRaises(s.Stop,self.check,lazy=kind)
    def test_bad_bounds(self):
        self.assertRaises(s.Stop,s.inspect_links,sample(),[(s.BSM,b't',1)],{},(100000,1,0,0))
    def test_command_reader(self):
        own,deps,reg,idx=s.metadata(sample())
        self.assertIsNone(own)
        self.assertEqual(deps,[(p.encode('ascii'),0,0) for p in s.IMAGES[0][5]])
        self.assertEqual((reg,idx),({},(0,0,0,0)))
    def versions(self):
        rows=[]
        for i,spec in enumerate(s.IMAGES):
            own=None
            if i:
                name=[path for path,k in s.PROVIDERS.items() if k==i][0]
                own=(name.encode('ascii'),2,1)
            rows.append((own,[(path.encode('ascii'),4,2) for path in spec[5]]))
        return rows
    def test_version_floor(self):
        self.assertEqual(s.version_check(self.versions()),7)
    def test_old_library(self):
        rows=self.versions()
        rows[1]=((s.BSM.encode('ascii'),1,1),rows[1][1])
        self.assertRaises(s.Stop,s.version_check,rows)
    def test_wrong_provider(self):
        rows=self.versions()
        rows[1],rows[2]=rows[2],rows[1]
        self.assertRaises(s.Stop,s.version_check,rows)
    def test_wrong_order(self):
        rows=self.versions()
        rows[0][1].reverse()
        self.assertRaises(s.Stop,s.version_check,rows)
    def test_missing_id(self):
        rows=self.versions()
        rows[4]=(None,[])
        self.assertRaises(s.Stop,s.version_check,rows)

class Volume(unittest.TestCase):
    def test_mount(self):
        m="/dev/disk0s2 on / (hfs, local)\n/dev/disk2s2 on "+s.ROOT+" (hfs, local)"
        self.assertEqual(s.identify(m,[]),"disk2s2")
        for bad in ("",m.replace("disk2","disk0"),m+"\n"+m,m.replace("hfs","msdos")):
            self.assertRaises(s.Stop,s.identify,bad,[])
        self.assertRaises(s.Stop,s.identify,m,["SorbetG3-Test 1"])
    def test_bus(self):
        self.assertEqual(s.external("Protocol: FireWire"),"FireWire")
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")
        self.assertRaises(s.Stop,s.external,"Protocol: SATA")
    def test_link_and_digest(self):
        with tempfile.TemporaryDirectory() as d,patch.object(s,'ROOT',d):
            dev=os.stat(d).st_dev
            path=Path(d)/"file"
            path.write_bytes(b"demo")
            (Path(d)/"link").symlink_to(path)
            h=s.hashlib.sha256(b"demo").hexdigest()
            self.assertEqual(s.checked("file",dev,h)[0],b"demo")
            self.assertRaises(s.Stop,s.checked,"link",dev,h)
            self.assertRaises(s.Stop,s.checked,"file",dev+1,h)
            self.assertRaises(s.Stop,s.checked,"file",dev,"wrong")

if __name__=="__main__":
    unittest.main()
