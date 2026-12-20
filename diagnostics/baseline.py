#!/usr/bin/env python
# Local G3 diagnostic experiment. Python 2.5+, isolated output copies only.
import os, sys, struct, getopt
import faultmap as fm
import macho_headers as mh

LAUNCHD="sbin/launchd.original"
BSM="usr/lib/libbsm.dylib"
HASHES={
    LAUNCHD:"7f1d3d5d5b6e2a7de47375f5b732ab08098e6637d0e826fd7460ab0128964889",
    BSM:"e7bc61f47d85b796188743f25f97eff3893299f0205c8cb6098b481898376bee"
}
def load_original(root,name):
    path=fm.within(root,name)
    blob=mh.read_blob(path)
    if mh.sha(blob)!=HASHES[name]:raise mh.Error("source hash differs from 0.9 report: "+name)
    return path,blob
def entry_of(im):
    # Leopard PPC executables use LC_UNIXTHREAD with ppc_thread_state.
    _,_,_,_,n,sz,_=struct.unpack(">7I",im.read(0,28))
    cmds=im.read(28,sz);pos=0;entries=[]
    for i in range(n):
        c,z=struct.unpack(">2I",cmds[pos:pos+8])
        if c==5:
            j=8
            while j<z:
                if j+8>z:raise mh.Error("short thread flavor")
                flavor,count=struct.unpack(">2I",cmds[pos+j:pos+j+8])
                j+=8
                if count<1 or count>(z-j)//4:raise mh.Error("invalid thread state count")
                if flavor==1:
                    if count!=40:raise mh.Error("unexpected PPC thread state size")
                    entries.append(fm.u32(cmds[pos+j:pos+j+4]))
                j+=count*4
        pos+=z
    if len(entries)!=1:raise mh.Error("expected one PPC32 LC_UNIXTHREAD entry")
    entry=entries[0]
    sec=im.section(entry,True)
    if entry%4 or not sec or sec[:2]!=("__TEXT","__text"):
        raise mh.Error("entry not in executable __TEXT.__text")
    return entry
EXPECTED_ENTRY=0x1b58
EXPECTED_INIT=0x103e8
EXPECTED_INIT_SLOT=0x2288c

def checkpoint_points(im):
    # The 0.10 report identifies exactly one main-image initializer.
    # Verify the exact slot, pointer, section and entry in the known source.
    entry=entry_of(im)
    if entry!=EXPECTED_ENTRY:raise mh.Error("unexpected entry address")
    if im.inits:raise mh.Error("unexpected LC_ROUTINES")
    init_sections=[s for s in im.secs if (s[5]&255)==9 or s[1]=="__mod_init_func"]
    if len(init_sections)!=1:raise mh.Error("expected exactly one initializer section")
    sec=init_sections[0]
    if sec[:4]!=("__DATA","__mod_init_func",EXPECTED_INIT_SLOT,4) or sec[5]&255!=9:
        raise mh.Error("unexpected initializer section layout")
    if im.vm_offset(EXPECTED_INIT_SLOT,4)!=im.start+sec[4]:
        raise mh.Error("initializer pointer mapping differs")
    init=im.word(EXPECTED_INIT_SLOT)
    if init!=EXPECTED_INIT or init==entry:
        raise mh.Error("unexpected initializer pointer")
    for va in (entry,init):
        code=im.section(va,True)
        if va%4 or not code or code[:2]!=("__TEXT","__text"):
            raise mh.Error("checkpoint outside executable text")
    return entry,init

def stub_symbols(im,kind=8):
    # Map stub or non-lazy pointer entries using LC_DYSYMTAB's indirect symbol
    # table and LC_SYMTAB. This is an audit aid, not a proof of CFG.
    _,_,_,_,n,sz,_=struct.unpack(">7I",im.read(0,28))
    cmds=im.read(28,sz);pos=0;stubs=[];indirect=None
    for i in range(n):
        c,z=struct.unpack(">2I",cmds[pos:pos+8])
        raw=cmds[pos:pos+z]
        if c==0xb:
            if z!=80 or indirect is not None:
                raise mh.Error("unexpected LC_DYSYMTAB")
            indirect=struct.unpack(">2I",raw[56:64])
        elif c==1:
            ns=struct.unpack(">I",raw[48:52])[0]
            for j in range(ns):
                section=raw[56+j*68:124+j*68]
                va,ss,fo,align,ro,rn,fl,r1,r2=struct.unpack(">9I",section[32:])
                if fl&255==kind:
                    step=r2 if kind==8 else 4
                    if not step or ss%step or ss//step>100000:
                        raise mh.Error("invalid symbol stub section size")
                    stubs.append((va,ss,r1,step))
        pos+=z
    if not stubs or not indirect or not im.symtab:
        return {}
    symoff,nsyms,stroff,strsz=im.symtab
    indoff,nind=indirect
    if nsyms>500000 or strsz>32000000 or nind>500000:
        raise mh.Error("unexpected symbol table size")
    table=im.read(indoff,nind*4)
    syms=im.read(symoff,nsyms*12)
    strings=im.read(stroff,strsz)
    out={}
    for va,ss,first,step in stubs:
        if first+ss//step>nind:
            raise mh.Error("stub indirect symbol range out of bounds")
        for i in range(ss//step):
            idx=fm.u32(table[(first+i)*4:(first+i+1)*4])
            if idx&0xc0000000:continue
            if idx>=nsyms:raise mh.Error("invalid indirect symbol index")
            so=fm.u32(syms[idx*12:idx*12+4])
            if so>=strsz:raise mh.Error("invalid symbol string index")
            end=strings.find("\x00".encode("ascii"),so,min(strsz,so+4096))
            if end<0:raise mh.Error("unterminated symbol")
            out[va+i*step]=fm.text(strings[so:end])
    return out

# Stop addresses inherited from the 0.24-Fast-RO diagnostic.
TRAPS = (
    0x7ac4, 0x7ac0, 0x19da0, 0x74f4, 0x76ac, 0xb5ac,
    0xb624, 0xb648, 0xb678, 0x7a1c, 0x7a3c, 0x7a68,
    0x7a94, 0x7910, 0x89c4, 0x7d98, 0x8db0, 0x8dd0,
    0x8d90, 0x8b30, 0x8d38, 0x8d58, 0x8cf4, 0x8d18,
    0x8cd4, 0x10408,
)

def write_new(path,blob):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,420)
    f=os.fdopen(fd,"wb")
    try:f.write(blob)
    finally:f.close()
    if mh.read_blob(path)!=blob:raise mh.Error("output verification failed: "+path)
