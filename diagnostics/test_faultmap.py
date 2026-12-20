"""Modern Python tests of generated synthetic PPC32/fat/cache files.
The fixtures contain no Apple code. Real Leopard cache must be checked on hardware.
"""
import contextlib, hashlib, io, os, struct, tempfile, unittest
import faultmap as f
def p(*v):return struct.pack(">"+"I"*len(v),*v)
def image(base=0,cacheoff=0):
    section=lambda name,addr,size,off,flags:struct.pack(">16s16s9I",name,b"__TEXT",addr,size,off,2,0,0,flags,0,0)
    seg=struct.pack(">2I16s8I",1,56+2*68,b"__TEXT",base,0x1000,cacheoff,0x1000,5,5,2,0)
    seg+=section(b"__text",base+0x200,0x100,cacheoff+0x200,0x80000400)
    seg+=section(b"__mod_init_func",base+0x300,4,cacheoff+0x300,9)
    sym=p(2,24,cacheoff+0x400,1,cacheoff+0x420,16)
    cmds=seg+sym
    hdr=p(0xfeedface,18,10,6,2,len(cmds),0)
    data=bytearray(0x1000);data[:len(hdr+cmds)]=hdr+cmds
    for off in range(0x200,0x300,4):data[off:off+4]=p(0x60000000)
    data[0x220:0x224]=p(0x100004c4)
    data[0x300:0x304]=p(base+0x210)
    data[0x400:0x40c]=struct.pack(">IBBHI",1,0xf,1,0,base+0x200)
    data[0x420:0x430]=b"\0_my_function\0\0\0"
    return bytes(data)
def cache(base=0x90000000):
    b=bytearray(0x2000)
    b[:16]=b"dyld_v1      ppc"
    b[16:32]=p(0x80,1,0xa0,1)
    b[0x80:0xa0]=struct.pack(">3Q2I",base,0x1000,0x1000,5,5)
    name=b"/usr/lib/libSystem.B.dylib\0"
    b[0xa0:0xc0]=struct.pack(">3Q2I",base,0,0,0x200,0)
    b[0x200:0x200+len(name)]=name
    b[0x1000:]=image(base,0x1000)
    return bytes(b)
def fat(data):
    b=bytearray(0x1000+len(data));b[:28]=p(0xcafebabe,1,18,10,0x1000,len(data),12);b[0x1000:]=data;return bytes(b)
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root,"usr/lib"))
        os.makedirs(os.path.join(self.root,"private/var/db/dyld"))
        self.lib=os.path.join(self.root,f.LIB)
        self.cache=os.path.join(self.root,"private/var/db/dyld/dyld_shared_cache_ppc")
        with open(self.lib,"wb") as h:h.write(fat(image()))
        with open(self.cache,"wb") as h:h.write(cache())
    def tearDown(self):self.tmp.cleanup()
    def test_classify(self):
        self.assertIn("vxor",f.classify(0x100004c4,0))
        self.assertIn("lvx",f.classify(0x7c0248ce,0))
        self.assertIn("stvx",f.classify(0x7c0111ce,0))
        self.assertEqual(f.classify(0x48000009,0x1000),"bl 0x00001008")
    def test_image(self):
        r=f.Reader(self.lib)
        try:
            self.assertEqual(f.ppc_slices(r),[(0x1000,0x1000)])
            i=f.Image(r,0x1000,0x1000,"lib")
            self.assertEqual(i.vm_offset(0x220,4),0x1220)
            self.assertEqual(i.word(0x220),0x100004c4)
            self.assertEqual(i.init_values(),[(0x210,"__TEXT.__mod_init_func+0x0")])
            self.assertEqual(i.nearest(0x220),[(0x200,"_my_function",1)])
            self.assertIsNone(i.section(0x300,True))
        finally:r.close()
    def test_cache(self):
        r=f.Reader(self.cache)
        try:
            c=f.Cache(r)
            self.assertEqual(c.vm_offset(0x90000220,4),0x1220)
            self.assertEqual(c.images,[(0x90000000,"/"+f.LIB)])
            i=c.image(*c.images[0])
            self.assertEqual(i.word(0x90000220),0x100004c4)
            self.assertEqual(i.nearest(0x90000220),[(0x90000200,"_my_function",1)])
            self.assertEqual(i.init_values(),[(0x90000210,"__TEXT.__mod_init_func+0x0")])
        finally:r.close()
    def test_integration(self):
        def digest(path):
            with open(path,"rb") as inp:return hashlib.sha256(inp.read()).hexdigest()
        prior=[digest(self.cache),digest(self.lib)]
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):f.run(self.root,0x90000220,0x90000230,0x90000210)
        s=buf.getvalue()
        for expected in ("STARTUP ANCHOR MATCH","ORIGINAL CORRELATION","17/17 surrounding words equal","CACHE RAW FAULT PC runtime=0x90000220 cache+0x1220 word=0x100004c4","INIT-BASED SLIDE CANDIDATE","_my_function","No files modified"):
            self.assertIn(expected,s)
        self.assertEqual(prior,[digest(self.cache),digest(self.lib)])
    def test_cache_bounds(self):
        r=f.Reader(self.cache)
        try:
            c=f.Cache(r)
            with self.assertRaises(f.FormatError):c.vm_offset(0x90000ffe,4)
        finally:r.close()
    def test_root_guard(self):
        with self.assertRaises(f.FormatError):f.run("/")
        os.symlink("/etc/passwd",os.path.join(self.root,"escape"))
        with self.assertRaises(f.FormatError):f.within(self.root,"escape")
    def test_bad_fat(self):
        with open(self.lib,"wb") as out:out.write(p(0xcafebabe,1,18,10,0x1000,1234,12))
        r=f.Reader(self.lib)
        try:
            with self.assertRaises(f.FormatError):f.ppc_slices(r)
        finally:r.close()
if __name__=="__main__":unittest.main()
