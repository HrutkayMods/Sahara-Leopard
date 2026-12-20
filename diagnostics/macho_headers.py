#!/usr/bin/env python
# Python 2.5-compatible validated PPC Mach-O header routines.
import os, sys, struct, hashlib, getopt, stat
import faultmap as fm

LIMIT = 64*1024*1024
class Error(Exception): pass
class BlobReader:
    def __init__(self, blob):
        self.blob=blob; self.size=len(blob)
    def read(self, off, n):
        if off<0 or n<0 or off+n>self.size: raise Error("read outside image")
        return self.blob[off:off+n]
def sha(blob): return hashlib.sha256(blob).hexdigest()
def read_blob(path):
    s=os.stat(path)
    if not stat.S_ISREG(s.st_mode) or s.st_size<28 or s.st_size>LIMIT:
        raise Error("not a bounded regular Mach-O file: "+path)
    f=open(path,"rb")
    try: blob=f.read(LIMIT+1)
    finally: f.close()
    if len(blob)!=s.st_size: raise Error("size changed during read: "+path)
    return blob
def inspect(blob, expected_type=2):
    r=BlobReader(blob)
    magic=struct.unpack(">I",r.read(0,4))[0]
    outer=None
    if magic==fm.PPC_MAGIC:
        base=0; size=r.size
    elif magic in (fm.FAT,fm.FAT_SWAP):
        endian=">"
        if magic==fm.FAT_SWAP: endian="<"
        n=struct.unpack(endian+"I",r.read(4,4))[0]
        if not 1<=n<=128: raise Error("bad fat entry count")
        table=r.read(8,n*20); ranges=[]; ppcs=[]
        for i in range(n):
            cpu,sub,off,sz,al=struct.unpack(endian+"5I",table[i*20:i*20+20])
            if al>30 or off%(1<<al) or off<8+n*20 or sz<28 or off+sz>r.size:
                raise Error("invalid fat slice bounds/alignment")
            ranges.append((off,off+sz))
            if cpu==fm.PPC: ppcs.append((off,sz,sub,8+i*20+4,endian))
        ranges.sort()
        for i in range(1,len(ranges)):
            if ranges[i-1][1]>ranges[i][0]: raise Error("overlapping fat slices")
        if len(ppcs)!=1: raise Error("expected exactly one PPC32 slice")
        base,size,sub,off,endian=ppcs[0]
        outer=(off,endian,sub)
    else: raise Error("not PPC32 Mach-O or universal binary")
    im=fm.Image(r,base,size,"image")
    raw_sub=struct.unpack(">I",r.read(base+8,4))[0]
    if im.typ!=expected_type: raise Error("unexpected Mach-O filetype %d (expected %d)"%(im.typ,expected_type))
    if outer is not None and outer[2]!=raw_sub:
        raise Error("fat and inner PPC subtype disagree")
    if raw_sub not in (0,9,10,11):
        raise Error("unexpected PPC32 subtype %d; no relabeling attempted"%raw_sub)
    return r,im,raw_sub,outer
def apply_header(blob,edits):
    pos=0; chunks=[]
    for off,old,new,label in sorted(edits):
        if off<pos or blob[off:off+len(old)]!=old or len(old)!=len(new):
            raise Error("subtype edit precondition failed")
        chunks.extend([blob[pos:off],new]);pos=off+len(old)
    chunks.append(blob[pos:])
    return "".encode("ascii").join(chunks)
