#!/usr/bin/env python
# Read-only PowerPC Mach-O / early dyld shared-cache crash address mapper.
# Uses Python 2.5 compatible syntax and standard libraries. Also runs on 3.x.
import os, sys, struct, hashlib, getopt, glob
try:
    wide = long
except NameError:
    wide = int
H=lambda s:wide(s,16)
MASK=H("ffffffff")
PPC=18
PPC_MAGIC=H("feedface")
FAT=H("cafebabe")
FAT_SWAP=H("bebafeca")
PC=H("90fecf20")
LR=H("90ff2898")
INIT=H("90f52dc0")
LIB="usr/lib/libSystem.B.dylib"
PATHS=[LIB,"usr/lib/dyld","bin/bash","usr/lib/libncurses.5.4.dylib",
       "usr/lib/libiconv.2.dylib","usr/lib/libgcc_s.1.dylib",
       "usr/lib/system/libmathCommon.A.dylib"]
VMX={6:"lvsl",7:"lvebx",38:"lvsr",39:"lvehx",71:"lvewx",103:"lvx",
     135:"stvebx",167:"stvehx",199:"stvewx",231:"stvx",359:"lvxl",
     487:"stvxl",342:"dst",374:"dstst",822:"dss"}
def out(s):
    sys.stdout.write(str(s)+"\n")
def text(b):
    return b.decode("ascii","replace").split("\x00",1)[0]
def num(fmt,b):
    return struct.unpack(fmt,b)
def u32(b):
    return num(">I",b)[0]&MASK
def signed(n,bits):
    if n&(1<<(bits-1)):return n-(1<<bits)
    return n
def classify(w,addr):
    op=w>>26
    a=(w>>16)&31; b=(w>>11)&31; d=(w>>21)&31
    if op==4:
        # Some of the classic VMX logical instructions, otherwise family only.
        m={0x404:"vand",0x444:"vandc",0x484:"vor",0x4c4:"vxor",0x504:"vnor"}.get(w&0x7ff)
        if m:return "%s v%d,v%d,v%d [VMX]"%(m,d,a,b)
        return "VMX primary opcode 4 candidate (XO=0x%03x)"%(w&0x7ff)
    if op==31 and not w&1:
        m=VMX.get((w>>1)&1023)
        if m:return "%s v%d,r%d,r%d [VMX candidate]"%(m,d,a,b)
    if op==18:
        dest=signed(w&0x03fffffc,26)
        if not w&2:dest+=addr
        m="b"
        if w&1:m+="l"
        if w&2:m+="a"
        return "%s 0x%08x"%(m,dest&MASK)
    if op==16:
        dest=signed(w&0xfffc,16)
        if not w&2:dest+=addr
        return "bc%s BO=%d BI=%d -> 0x%08x"%("l" if w&1 else "",d,a,dest&MASK)
    if w==H("4e800020"):return "blr"
    if w==H("4e800421"):return "bctrl"
    if w==H("60000000"):return "nop"
    if w==0:return "zero word (reserved instruction if executed)"
    if op in (14,15):return "%s r%d,r%d,%d"%({14:"addi",15:"addis"}[op],d,a,signed(w&65535,16))
    if op in (32,33,34,36,37,38,40,44):
        return "%s r%d,%d(r%d)"%({32:"lwz",33:"lwzu",34:"lbz",36:"stw",37:"stwu",38:"stb",40:"lhz",44:"sth"}[op],d,signed(w&65535,16),a)
    return "opcode %d (raw word; not fully decoded)"%op

class FormatError(Exception):pass
class Reader:
    def __init__(self,path):
        self.path=path
        self.f=open(path,"rb");self.size=os.fstat(self.f.fileno()).st_size
    def read(self,o,n):
        if o<0 or n<0 or o>self.size or n>self.size-o:raise FormatError("out of file bounds")
        self.f.seek(o);v=self.f.read(n)
        if len(v)!=n:raise FormatError("truncated read")
        return v
    def name(self,o):return text(self.read(o,min(4096,self.size-o)))
    def close(self):self.f.close()

class Image:
    def __init__(self,r,start,length,label,cache=None):
        self.r=r;self.start=start;self.length=length;self.label=label;self.cache=cache
        hdr=self.read(0,28)
        magic,cpu,sub,typ,n,sz,flags=num(">7I",hdr)
        if magic!=PPC_MAGIC or cpu!=PPC:raise FormatError("not a big-endian PPC32 Mach-O")
        self.sub=sub&0xffffff;self.typ=typ;self.segs=[];self.secs=[];self.inits=[];self.symtab=None
        if sz>1048576 or n>sz//8:raise FormatError("bad load commands")
        cmds=self.read(28,sz);p=0
        for i in range(n):
            if p+8>len(cmds):raise FormatError("truncated load command")
            c,z=num(">2I",cmds[p:p+8])
            if z<8 or z%4 or p+z>len(cmds):raise FormatError("invalid load command size")
            raw=cmds[p:p+z]
            if c==1:
                if z<56:raise FormatError("short segment")
                name=text(raw[8:24]);vm,vs,fo,fs,maxp,ip,ns,sflags=num(">8I",raw[24:56])
                self.segs.append((name,vm,vs,fo,fs,ip))
                if ns>(z-56)//68:raise FormatError("section count out of bounds")
                for j in range(ns):
                    sec=raw[56+68*j:124+68*j]
                    sn=text(sec[:16]);sg=text(sec[16:32]);va,ss,so,align,ro,rn,fl,r1,r2=num(">9I",sec[32:])
                    self.secs.append((sg,sn,va,ss,so,fl,ip))
            elif c==2 and z>=24:self.symtab=num(">4I",raw[8:24])
            elif c==0x11 and z>=40:self.inits.append((u32(raw[8:12]),"LC_ROUTINES"))
            p+=z
        if p!=sz:raise FormatError("load command size mismatch")
        self.symbols=None
    def read(self,o,n):
        if o<0 or n<0 or o+n>self.length:raise FormatError("outside image")
        return self.r.read(self.start+o,n)
    def section(self,a,exe=False):
        for s in self.secs:
            if s[2]<=a and a+4<=s[2]+s[3]:
                if (s[5]&255) in (1,12,18):continue
                if exe and not (s[6]&4 and ((s[5]&H("80000400")) or s[1] in ("__text","__symbol_stub","__picsymbolstub1","__picsymbolstub2"))):continue
                return s
        return None
    def vm_offset(self,a,n):
        if self.cache:return self.cache.vm_offset(a,n)
        for sg,va,vs,fo,fs,ip in self.segs:
            if va<=a and a+n<=va+min(vs,fs):
                o=fo+a-va
                if o+n>self.length:raise FormatError("section beyond slice")
                return self.start+o
        raise FormatError("not file-backed in this image")
    def word(self,a):return u32(self.r.read(self.vm_offset(a,4),4))
    def init_values(self):
        v=list(self.inits)
        for sg,sn,va,sz,fo,flags,ip in self.secs:
            if (flags&255)==9 or sn=="__mod_init_func":
                for off in range(0,min(sz,4096)-3,4):
                    try:v.append((self.word(va+off),sg+"."+sn+"+0x%x"%off))
                    except FormatError:pass
        return v
    def symbol_list(self):
        if self.symbols is not None:return self.symbols
        self.symbols=[]
        if not self.symtab:return self.symbols
        symoff,n,stroff,strsz=self.symtab
        if not n or n>500000 or strsz>32000000:return self.symbols
        # In a shared cache the classic LC_SYMTAB offsets are cache-wide;
        # reject out-of-bounds entries and require section-consistent value.
        if self.cache:base=0;end=self.r.size
        else:base=self.start;end=self.start+self.length
        if base+symoff+n*12>end or base+stroff+strsz>end:return self.symbols
        syms=self.r.read(base+symoff,n*12);strings=self.r.read(base+stroff,strsz)
        for i in range(n):
            so,ty,se,desc,val=num(">IBBHI",syms[12*i:12*i+12])
            if ty&0xe0 or ty&0x0e!=0x0e or not (0<se<=len(self.secs)) or so>=strsz:continue
            sec=self.secs[se-1]
            if not (sec[2]<=val<sec[2]+sec[3]):continue
            endname=strings.find("\x00".encode("ascii"),so,min(strsz,so+1024))
            if endname<0:continue
            self.symbols.append((val,text(strings[so:endname]),se))
        self.symbols.sort()
        return self.symbols
    def nearest(self,a):
        s=self.section(a)
        if not s:return []
        number=self.secs.index(s)+1
        before=[];after=[]
        for x in self.symbol_list():
            if x[2]!=number:continue
            if x[0]<=a:before.append(x)
            elif len(after)<3:after.append(x)
        return before[-4:]+after
    def brief(self):
        out("  PPC32 subtype=%d file/slice base=0x%x size=0x%x"%(self.sub,self.start,self.length))
        for name,vm,vs,fo,fs,ip in self.segs:
            out("  SEG %-12s vm=0x%08x-0x%08x fileoff=0x%x filesize=0x%x prot=%d"%(name,vm,vm+vs,fo,fs,ip))
        for a,kind in self.init_values():out("  initializer pointer 0x%08x (%s)"%(a,kind))
    def dump(self,a,label,slide=0,radius=64):
        s=self.section(a,True)
        if not s:return False
        o=self.vm_offset(a,4)
        out("  %s runtime=0x%08x imageVA=0x%08x file+0x%x section=%s.%s"%(label,a+slide,a,o,s[0],s[1]))
        for val,name,se in self.nearest(a):out("    symbol 0x%08x %s (delta %+d)"%(val,name,a-val))
        low=max(a-radius,s[2]);high=min(a+radius,s[2]+s[3]-4)
        va=low
        while va<=high:
            w=self.word(va)
            marker=" >>> " if va==a else "     "
            out("%s0x%08x  file+0x%08x  %08x  %s"%(marker,va+slide,self.vm_offset(va,4),w,classify(w,va+slide)))
            va+=4
        return True

def ppc_slices(r):
    magic=u32(r.read(0,4))
    if magic==PPC_MAGIC:return [(0,r.size)]
    if magic not in (FAT,FAT_SWAP):return []
    endian=">"
    if magic==FAT_SWAP:endian="<"
    n=num(endian+"I",r.read(4,4))[0]
    if n>128:raise FormatError("too many fat entries")
    table=r.read(8,n*20); result=[]
    for i in range(n):
        cpu,sub,off,sz,al=num(endian+"5I",table[i*20:i*20+20])
        if cpu==PPC:
            if off+sz>r.size:raise FormatError("fat slice out of file")
            result.append((off,sz))
    return result

class Cache:
    def __init__(self,r):
        self.r=r
        raw=r.read(0,32);self.magic=text(raw[:16])
        if not self.magic.startswith("dyld_v") or "ppc" not in self.magic or "ppc64" in self.magic:raise FormatError("not a recognized PPC32 cache")
        mo,mc,io,ic=num(">4I",raw[16:])
        if mc<1 or mc>32 or ic>10000:raise FormatError("unexpected cache tables")
        self.maps=[];self.images=[]
        for i in range(mc):
            a,sz,o,mx,ip=num(">3Q2I",r.read(mo+32*i,32))
            if o+sz>r.size:raise FormatError("cache map beyond file")
            self.maps.append((a,sz,o,mx,ip))
        for i in range(ic):
            a,mt,ino,po,pad=num(">3Q2I",r.read(io+32*i,32))
            self.images.append((a,r.name(po)))
        self.images.sort()
    def vm_offset(self,a,n):
        for va,sz,o,mx,ip in self.maps:
            if va<=a and a+n<=va+sz:return o+(a-va)
        raise FormatError("address outside cache mappings")
    def image(self,a,path):
        o=self.vm_offset(a,28)
        return Image(self.r,o,self.r.size-o,path,self)
    def report(self,targets,originals):
        out("  magic=%s images=%d"%(self.magic,len(self.images)))
        for va,sz,o,mx,ip in self.maps:
            out("  map 0x%08x-0x%08x file+0x%x prot=%d"%(va,va+sz,o,ip))
        selected={}
        # The containing image can be validated by its executable sections.
        for target,addr in targets:
            before=[x for x in self.images if x[0]<=addr]
            for a,path in before[-4:]:selected[(a,path)]=1
        for a,path in self.images:
            if path=="/"+LIB:selected[(a,path)]=1
        found=False
        for a,path in sorted(selected):
            try:im=self.image(a,path)
            except FormatError:continue
            matches=[(label,va) for label,va in targets if im.section(va,True)]
            if not matches and path!="/"+LIB:continue
            out("\nCACHE IMAGE %s at 0x%08x"%(path,a));im.brief()
            if path=="/"+LIB:
                for initaddr,kind in im.init_values():
                    if initaddr==targets[-1][1]:out("  STARTUP ANCHOR MATCH: cached initializer pointer equals observed dyld initializer ("+kind+")")
            for label,addr in matches:
                found=True;im.dump(addr,label)
                cached_sec=im.section(addr,True)
                for orig in originals.get(path,[]):
                    for origsec in orig.secs:
                        if origsec[:2]!=cached_sec[:2]:continue
                        off=addr-cached_sec[2]
                        if off<0 or off+4>origsec[3]:continue
                        orig_va=origsec[2]+off
                        if not orig.section(orig_va,True):continue
                        # Validate local context (relocations may differ).
                        n_eq=0;n_total=0
                        for delta in range(-32,33,4):
                            p1=addr+delta;p2=orig_va+delta
                            if not im.section(p1,True) or not orig.section(p2,True):continue
                            n_total+=1
                            if im.word(p1)==orig.word(p2):n_eq+=1
                        out("  ORIGINAL CORRELATION %s PPC subtype %d (same section-relative offset); %d/%d surrounding words equal"%(path,orig.sub,n_eq,n_total))
                        orig.dump(orig_va,label+" original candidate",addr-orig_va)
        for label,addr in targets:
            try:off=self.vm_offset(addr,4)
            except FormatError:continue
            w=u32(self.r.read(off,4))
            out("CACHE RAW %s runtime=0x%08x cache+0x%x word=0x%08x (%s)"%(label,addr,off,w,classify(w,addr)))
        if not found:out("  No validated executable-section owner in this cache.")
        return found

def within(root,path):
    p=os.path.realpath(os.path.join(root,path))
    if not p.startswith(root+os.sep):raise FormatError("path resolves outside target volume")
    return p

def run(root,pc=PC,lr=LR,init=INIT):
    root=os.path.realpath(root)
    if root=="/" or not os.path.isdir(root):raise FormatError("use an existing external test-volume root, not /")
    if not os.path.isfile(within(root,LIB)):raise FormatError("target does not contain libSystem")
    targets=[("FAULT PC",pc),("LR",lr),("INITIALIZER",init)]
    out("SorbetG3 FaultMap 0.5 -- READ ONLY")
    out("Target volume: "+root)
    for name,a in targets:out("%s = 0x%08x"%(name,a))
    originals={};readers=[];cache_found=False
    try:
        for path in PATHS:
            try:
                r=Reader(within(root,path));readers.append(r)
                out("\nON-DISK /"+path)
                slices=ppc_slices(r)
                if not slices:out("  no PPC32 slice");continue
                ims=[]
                for a,n in slices:
                    im=Image(r,a,n,path);ims.append(im)
                    im.brief()
                    # Hash PPC slice in chunks without reading entire file.
                    sha=hashlib.sha256();off=0
                    while off<n:
                        part=r.read(a+off,min(65536,n-off));sha.update(part);off+=len(part)
                    out("  PPC slice SHA-256: "+sha.hexdigest())
                    for label,va in targets:im.dump(va,label+" unrelocated candidate")
                    if path==LIB:
                        slides={}
                        for va,kind in im.init_values():
                            if va and im.section(va,True) and (init-va)%4096==0:
                                slides[init-va]=kind
                        for slide in sorted(slides):
                            out("  INIT-BASED SLIDE CANDIDATE %+d (0x%08x) using %s; NOT validated live"%(slide,slide&MASK,slides[slide]))
                            for label,va in targets:
                                im.dump(va-slide,label+" slide candidate",slide)
                originals["/"+path]=ims
            except (IOError,OSError,FormatError,struct.error):
                out("  "+path+": "+str(sys.exc_info()[1]))
        seen={}
        for directory in ("private/var/db/dyld","var/db/dyld","System/Library/Caches/com.apple.dyld"):
            try:dirpath=within(root,directory)
            except FormatError:continue
            if not os.path.isdir(dirpath):continue
            out("\nCache directory: "+dirpath)
            for path in sorted(glob.glob(os.path.join(dirpath,"dyld_shared_cache_ppc*"))):
                resolved=os.path.realpath(path)
                if not resolved.startswith(root+os.sep) or resolved in seen:continue
                seen[resolved]=1
                if path.endswith(".map"):
                    out("  map file: "+os.path.basename(path))
                    f=open(resolved,"r")
                    try:
                        for line in f:
                            if "libSystem.B.dylib" in line:out("  "+line.rstrip())
                    finally:f.close()
                    continue
                if not os.path.isfile(resolved):continue
                out("\nCACHE FILE "+os.path.basename(path))
                try:
                    r=Reader(resolved);readers.append(r);c=Cache(r)
                    if c.report(targets,originals):cache_found=True
                except (IOError,OSError,FormatError,struct.error):
                    out("  cache error: "+str(sys.exc_info()[1]))
        if not cache_found:out("\nNo cache executable owner validated; inspect slide candidates or collect live instruction bytes.")
        out("\nNo files modified. All mappings are disk-derived candidates until confirmed against runtime.")
    finally:
        for r in readers:r.close()

def main():
    try:
        opts,args=getopt.getopt(sys.argv[1:],"",["root=","pc=","lr=","init="])
        d=dict(opts)
        if args or "--root" not in d:raise FormatError("usage: python faultmap.py --root /Volumes/SorbetG3-Test [--pc 0x... --lr 0x... --init 0x...]")
        run(d["--root"],wide(d.get("--pc","%x"%PC),16),wide(d.get("--lr","%x"%LR),16),wide(d.get("--init","%x"%INIT),16))
    except (IOError,OSError,FormatError,ValueError,struct.error):
        out("ERROR: "+str(sys.exc_info()[1]));return 1
    return 0
if __name__=="__main__":sys.exit(main())
