"""Offline only. Run with Python 3 on the development host."""
import contextlib, io, os, struct, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import startup130 as s

def fixture(paths=None):
    buf=bytearray(8192)
    addr=0x90000000
    paths=paths or list(s.LIBS)+['/private/other']
    struct.pack_into('>16s4I',buf,0,s.MAGIC,32,1,64,len(paths))
    struct.pack_into('>3Q2I',buf,32,addr,len(buf),0,5,5)
    for i,path in enumerate(paths):
        off=4096+256*i
        po=1024+128*i
        struct.pack_into('>3Q2I',buf,64+i*32,addr+off,1000,42,po,0)
        name=path.encode('ascii')
        buf[po:po+len(name)]=name
        struct.pack_into('>7I',buf,off,0xfeedface,18,10,6,1,8,0)
    return buf

def index(buf):
    return s.cache_index(io.BytesIO(buf),len(buf))

class Inventory(unittest.TestCase):
    def test_paths(self):
        r=index(fixture())
        self.assertEqual(set(r),set(s.LIBS))
        self.assertEqual(r[s.MATH],(10,1000,42))
    def test_missing(self):
        r=index(fixture([s.BSM,'/usr/lib/libmathCommon.A.dylib']))
        self.assertEqual(list(r),[s.BSM])
        lines=s.compare({s.BSM:(10,SimpleNamespace(st_ino=42,st_mtime=1000))},r)
        self.assertIn('file ID same, mtime same',lines[0])
        self.assertEqual(sum('not listed' in line for line in lines),3)
    def test_metadata(self):
        r={s.GCC:(0,0,42)}
        text='\n'.join(s.compare({s.GCC:(10,SimpleNamespace(st_ino=44444,st_mtime=12345))},r))
        self.assertIn('subtype 0 (different), file ID different, mtime unset',text)
        self.assertNotIn('44444',text)
        self.assertNotIn('12345',text)
    def test_no_other_names(self):
        disk=dict((k,(10,SimpleNamespace(st_ino=42,st_mtime=1000))) for k in s.LIBS)
        self.assertNotIn('/private/other','\n'.join(s.compare(disk,index(fixture()))))
    def test_short(self):
        for size in (0,20,32,128,4096,8191):
            self.assertRaises(s.Stop,index,fixture()[:size])
    def test_wrong_arch(self):
        for magic in (b'dyld_v1   ppc64',b'dyld_v1    i386',b'dyld_v2     ppc'):
            data=fixture()
            data[:16]=magic.ljust(16,b'\0')
            self.assertRaises(s.Stop,index,data)
    def test_tables(self):
        for pos,value in [(16,0),(20,0),(20,33),(24,34),(28,0),(28,10001),(24,8100),(88,9999)]:
            b=fixture()
            struct.pack_into('>I',b,pos,value)
            self.assertRaises(s.Stop,index,b)
    def test_duplicate(self):
        self.assertRaises(s.Stop,index,fixture([s.BSM,s.BSM]))
    def test_mapping(self):
        for pos,value in [(40,0),(40,8193),(48,100),(64,0),(64,0x90001fff)]:
            b=fixture()
            struct.pack_into('>Q',b,pos,value)
            self.assertRaises(s.Stop,index,b)
    def test_image(self):
        for pos in (4096,4100,4108):
            b=fixture()
            struct.pack_into('>I',b,pos,1)
            self.assertRaises(s.Stop,index,b)
    def test_unterminated(self):
        b=fixture()
        b[-64:]=b'A'*64
        struct.pack_into('>I',b,88,len(b)-64)
        self.assertRaises(s.Stop,index,b)
    def test_volume(self):
        root='/dev/disk0s3 on / (hfs, local)'
        spare='/dev/disk2s10 on /Volumes/SorbetG3-Test (hfs, local, read-only)'
        table=root+'\n'+spare
        self.assertEqual(s.identify(table,[]),'disk2s10')
        for sample in (root,spare,table.replace('disk2','disk0'),table+'\n'+spare,table.replace('hfs','msdos')):
            self.assertRaises(s.Stop,s.identify,sample,[])
        self.assertRaises(s.Stop,s.identify,table,['SorbetG3-Test 1'])
    def test_external(self):
        self.assertEqual(s.external('Protocol: FireWire\nInternal: No'),'FireWire')
        self.assertRaises(s.Stop,s.external,'Protocol: FireWire\nInternal: Yes')
        with patch.object(s,'output',return_value='Protocol: USB'),patch.object(s,'identify',return_value='disk2s3'),patch.object(s.os,'listdir',return_value=[]):
            self.assertRaises(s.Stop,s.target)
    def test_volume_change(self):
        with patch.object(s,'target',side_effect=[('a','FireWire',1),('b','FireWire',2)]),patch.object(s,'baseline'),patch.object(s,'disk_info'),patch.object(s,'say'),patch.object(s,'inspect_cache') as read:
            self.assertRaises(s.Stop,s.run)
            read.assert_not_called()
    def test_missing_cache(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp),patch.object(s,'references'),patch.object(s,'say'):
            self.assertRaisesRegex(s.Stop,'missing',s.inspect_cache,os.stat(tmp).st_dev,{})

    def test_links(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp):
            path=Path(tmp)
            (path/'real').write_bytes(b'content')
            (path/'link').symlink_to(path/'real')
            (path/'alias').symlink_to(path)
            for name in ('link','alias/real'):
                self.assertRaises(s.Stop,s.open_input,name,path.stat().st_dev,100)
            self.assertRaises(s.Stop,s.open_input,'real',-1,100)
            self.assertRaises(s.Stop,s.open_input,'real',path.stat().st_dev,2)
    def test_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp):
            root=Path(tmp)
            (root/'sbin').mkdir()
            for rel in ['s126','sbin/'+s.SAVE,'sbin/'+s.TEMP]:
                (root/rel).touch()
                with self.assertRaisesRegex(s.Stop,'Unexpected '+rel):
                    s.baseline(root.stat().st_dev)
                (root/rel).unlink()
    def test_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp):
            p=Path(tmp)/'file'
            p.write_bytes(b'abc')
            f,st=s.open_input('file',p.stat().st_dev,100)
            with f:
                p.write_bytes(b'changed')
                self.assertRaises(s.Stop,s.stable,f,'file',st)

def simulated(code,uid,addr=s.EARLY_INIT,init=None):
    if init is None:init=addr
    start=8192
    delta=4096
    base=addr-start-delta
    buf=fixture()
    buf.extend(b'\x00'*(delta+len(code)+4))
    struct.pack_into('>3Q2I',buf,32,base,len(buf),0,5,5)
    for j in range(5):
        off=start if j==2 else 4096+256*j
        struct.pack_into('>Q',buf,64+j*32,base+off)
    def segment(name,sec,va,sz,prot,pos):
        header=struct.pack('>2I16s8I',1,124,name,va,sz,0,sz,7,prot,1,0)
        return header+struct.pack('>16s16s9I',sec,name,pos,sz-(pos-va),0,2,0,0,0,0,0)
    cmds=segment(b'__TEXT',b'__text',addr-delta,delta+len(code),5,addr)
    cmds+=segment(b'__DATA',b'__mod_init_func',addr+len(code),4,3,addr+len(code))
    cmds+=struct.pack('>2I16s',27,24,uid)
    struct.pack_into('>7I',buf,start,0xfeedface,18,10,6,3,len(cmds),0)
    buf[start+28:start+28+len(cmds)]=cmds
    buf[start+delta:-4]=code
    struct.pack_into('>I',buf,len(buf)-4,init)
    return buf

def inspect(blob,refs):
    f=io.BytesIO(blob)
    records,maps,images=s.cache_index(f,len(blob),True)
    out=io.StringIO()
    with contextlib.redirect_stdout(out):
        s.inspect_text(f,len(blob),maps,images[s.SYSTEM],refs)
    return out.getvalue()

class Comparison(unittest.TestCase):
    def setUp(self):
        self.d=b'\x01'*384+b'\x00'*32
        self.o=b'\x02'*384+b'\x00'*32
        self.uid=b'example-build-id'
        self.refs=self.d,self.o,self.uid
    def test_disk(self):
        report=inspect(simulated(self.d,self.uid),self.refs)
        self.assertIn('disk 96, overlay 0, neither 0',report)
        self.assertIn('cache pointer: yes',report)
        self.assertNotIn('example-build-id',report)
    def test_overlay(self):
        self.assertIn('disk 0, overlay 96, neither 0',inspect(simulated(self.o,self.uid),self.refs))
    def test_mixed(self):
        code=self.o[:16]+b'\x03'*4+self.d[20:]
        self.assertIn('disk 91, overlay 4, neither 1',inspect(simulated(code,self.uid),self.refs))
    def test_site(self):
        report=inspect(simulated(self.o,self.uid,s.EARLY_PC-40),self.refs)
        self.assertIn('Earlier PC site matches overlay only',report)
        self.assertIn('cache pointer: no',report)
        self.assertIn('Earlier LR outside',report)
    def test_nearby(self):
        report=inspect(simulated(self.d,self.uid,s.EARLY_LR-40),self.refs)
        self.assertIn('Earlier LR site matches disk only. Nearby disk words equal: 16/16',report)
    def test_bad_init(self):
        for value in (0,s.EARLY_INIT+1,s.EARLY_INIT+len(self.d)):
            self.assertRaises(s.Stop,inspect,simulated(self.d,self.uid,init=value),self.refs)
    def test_uid_mismatch(self):
        self.assertRaises(s.Stop,inspect,simulated(self.d,b'wrong'),self.refs)
    def test_unequal(self):
        self.assertRaises(s.Stop,inspect,simulated(self.d[:-4],self.uid),self.refs)
    def test_ambiguous(self):
        self.assertRaises(s.Stop,s.vm_read,io.BytesIO(b'1234'),4,[(0,4,0),(0,4,0)],0,4)
    def test_bad_header(self):
        for index,value in [(16,0),(20,300000),(32,0),(28+48,23),(28+44,3),(28+56+36,8)]:
            blob=simulated(self.d,self.uid)
            struct.pack_into('>I',blob,8192+index,value)
            self.assertRaises(s.Stop,inspect,blob,self.refs)
    def test_unexpected_count(self):
        self.assertRaises(s.Stop,inspect,simulated(self.d,self.uid),(self.d,self.d,self.uid))

def example(markers=b'/bin/sh\x00/dev/console\x00',deps=(s.SYSTEM,),loader=s.LOADER):
    def link(cmd,path):
        prefix=12 if cmd==14 else 24
        name=path.encode('ascii')+b'\x00'
        n=(prefix+len(name)+3)&~3
        return struct.pack('>3I',cmd,n,prefix).ljust(prefix,b'\0')+name.ljust(n-prefix,b'\0')
    links=link(14,loader)+b''.join(link(12,p) for p in deps)
    offset=28+124+len(links)
    size=offset+len(markers)
    seg=struct.pack('>2I16s8I',1,124,b'__TEXT',0,size,0,size,7,5,1,0)
    sec=struct.pack('>16s16s9I',b'__cstring',b'__TEXT',offset,len(markers),offset,0,0,0,2,0,0)
    return struct.pack('>7I',0xfeedface,18,0,2,2+len(deps),offset-28,0)+seg+sec+links+markers

class SingleUser(unittest.TestCase):
    def test_exact_names(self):
        self.assertEqual(s.fixed_strings(example()),['/dev/console','/bin/sh'])
        self.assertEqual(s.fixed_strings(example(b'prefix/bin/sh\x00/dev/console2\x00/bin/bash')),[])
    def test_ppc_slice_only(self):
        raw=example()
        decoy=example(b'/etc/rc\x00')
        table=struct.pack('>12I',0xcafebabe,2,7,0,48,len(decoy),0,18,0,48+len(decoy),len(raw),0)
        sub,paths,ppc,req=s.header(table+decoy+raw,2,True)
        self.assertEqual(ppc,raw)
        self.assertNotIn('/etc/rc',s.fixed_strings(ppc))
    def test_private_names(self):
        out=io.StringIO()
        sample=example(b'/private/item\0/bin/sh\0',(s.SYSTEM,'/private/secret.dylib',s.SYSTEM))
        with contextlib.redirect_stdout(out):
            s.describe('bin/launchctl',sample,{s.SYSTEM.encode()})
        self.assertIn('1/2',out.getvalue())
        self.assertIn('Other paths: 1',out.getvalue())
        self.assertNotIn('private',out.getvalue())
        self.assertIn('Selected strings: /bin/sh.',out.getvalue())
    def test_loader(self):
        self.assertRaises(s.Stop,s.describe,'bin/sh',example(loader='/other'),set())
    def test_string_layout(self):
        for off in (28+48,28+56+36,28+56+40):
            a=bytearray(example())
            struct.pack_into('>I',a,off,500000)
            self.assertRaises(s.Stop,s.fixed_strings,bytes(a))
    def test_extra_index(self):
        f=fixture([s.SYSTEM,s.EXTRA[0]])
        index=set()
        data=s.cache_index(io.BytesIO(f),len(f),True,index)
        self.assertEqual(index,{s.SYSTEM.encode(),s.EXTRA[0].encode()})
        self.assertEqual(set(data[0]),{s.SYSTEM})
    def test_fixed_tools(self):
        self.assertRaises(s.Stop,s.read_tool,1,'bin/other')
    def test_file_modes_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp):
            p=Path(tmp)/'bin/sh'
            p.parent.mkdir()
            p.write_bytes(example())
            dev=p.stat().st_dev
            for mode in (0o644,0o4777,0o777):
                p.chmod(mode)
                self.assertRaises(s.Stop,s.read_tool,dev,'bin/sh')
            p.chmod(0o755)
            state=s.read_tool(dev,'bin/sh')[1]
            s.recheck(dev,{'bin/sh':state})
            p.write_bytes(b'changed')
            self.assertRaises(s.Stop,s.recheck,dev,{'bin/sh':state})
    def test_missing_and_link(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'ROOT',tmp):
            p=Path(tmp)/'bin/sh'
            p.parent.mkdir()
            dev=p.parent.stat().st_dev
            self.assertRaises(s.Stop,s.read_tool,dev,'bin/sh')
            p.symlink_to('bash')
            self.assertRaises(s.Stop,s.read_tool,dev,'bin/sh')
    def test_candidate_missing(self):
        out=io.StringIO()
        with patch.object(s,'checked',return_value=(example(),None)),patch.object(s,'read_tool',side_effect=[s.Stop('missing'),(example(),1),(example(),2)]),contextlib.redirect_stdout(out):
            obs,skipped=s.preflight(1,set())
        self.assertEqual(skipped,['bin/launchctl'])
        self.assertEqual(len(obs),2)
        self.assertIn('sh versus bash PPC32 content: same.',out.getvalue())
    def test_different_shells(self):
        out=io.StringIO()
        with patch.object(s,'checked',return_value=(example(),None)),patch.object(s,'read_tool',side_effect=[(example(),1),(example(),2),(example(deps=(s.GCC,)),3)]),contextlib.redirect_stdout(out):
            obs,skipped=s.preflight(1,set())
        self.assertFalse(skipped)
        self.assertIn('sh versus bash direct library sets: different.',out.getvalue())
        self.assertIn('sh versus bash PPC32 content: different.',out.getvalue())

if __name__=='__main__':
    unittest.main()
