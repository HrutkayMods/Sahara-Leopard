#!/usr/bin/env python
# Prepare isolated diagnostic from the exact hardware-passed 0.30 binary.
# Python 2.5+, source files untouched.
import os,sys,struct,getopt
import faultmap as fm
import macho_headers as mh
import baseline as prev
import plan_31 as plan

STAGE="s30"
FILES=(
 ("s30/launchd-checkpoint","ed9d0afd02e917777da9e3b1ef0f8a8fd548373a9573c23fa1fd29209d3f2a90"),
 ("s30/libbsm.dylib","cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c"),
 ("SaharaMount24/mount","077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3"),
 ("SaharaMount24/libutil.dylib","c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b"))
SAFE_IMPORTS=set((
 "_mach_msg","_socket","_fcntl$UNIX2003","_getifaddrs","_freeifaddrs","_ioctl",
 "___error","_basename","_calloc","_free","_getpid","_getuid","_kevent",
 "_mach_port_allocate","_mach_port_move_member","_malloc","_memcpy",
 "_signal","_snprintf$LDBL128","_sprintf$LDBL128","_strcpy","_strdup",
 "_strlen","_vm_allocate","_vm_deallocate"))
REQUIRED=(0x79ec,0x79fc,0x7a08,0x7a18,0x7ba0,0x7bc4,0x7bec,0x7bf4,0x7a88,0x7a90,0x7b90,0x7b94,0x7b98,0x7b9c,0x1567c,0x1575c,0x158d4,
 0x15950,0x15998,0x159e0,0x15a28,0x15a58,0x15ac4,0x15be0,
 0x7cb4,0x7cf0,0xa054,0xa3d4,0xa3e0,0x7a98,0x7ab8,0x7ae0,
 0xa124,0xa188,0xa0a0,0xa1d0,0xa204,0xa214,0xa270,0xa29c,0xa3f4,0xa408,0xa40c,0xa410,
 0xa2c0,0xa2d4,0xa2dc,0xa41c,0xa424,0xa348,0xa35c,0xa2f8,0xa304,0x93a0,0x208c,0x6f0c,
 0x6608,0x6678,0x66bc,0xa308,0xa340,0xa344,0xa364,0xa36c,0xa374,0xa220,0xa23c,
 0xa110,0xa378,0xa2e4,0xa2a0,0xa400,0xa404,0xa068,0x7c08,0x7c34,0x7c58,0xa074,
 0xa084,0xa3ac,0xa160,0xa34c,0xa338,0xa368,0xa1ec,0xa0bc,0xa1b4,0xa238,
 0x9fc0,0x9fc4,0xa010,0xa01c,0xa024,0x9fcc,0x9fd4,0x9fd8)

def graph_check(word,stubs):
    """Trace both outcomes of conditional branches from before socket setup.
    Match direct local calls to blr using a modeled stack. Imported functions
    are assumed to return normally. No library internals or register simulation.
    """
    anchors=((0x7a08,0x4bfffc45),(0x7a10,0x2f9fffff),(0x7a18,0x40be0188),
             (0x7ba0,0x3c80800c),(0x7bb0,0x60846502),(0x7bc4,0x48013561),
             (0x7bec,0x48003975),(0x7bf4,0x409efe94),(0x7a90,0x409e0100),
             (0x7b9c,0x48002395),(0x7abc,0x4200ffe8),(0x7ab8,0x41820028),
             (0x7ac0,0),(0x7ac8,0),(0x7acc,0),(0x7ad0,0),(0x7ad4,0),(0x7ad8,0),(0x7adc,0),(0x7ae0,0),(0x9f68,0x3e400002),(0xa3e0,0x3fa00300),(0xa3f0,0x4bfffd34))
    for a,v in anchors:
        if word(a)!=v:raise mh.Error("path anchor changed at 0x%08x"%a)
    data="".encode("ascii").join(struct.pack(">I",word(i)) for lo,hi in ((0x9fbc,0xa42c),)+plan.REPLY_RANGES for i in range(lo,hi,4))
    if mh.sha(data)!=plan.LOOP_HASH or stubs.get(0x1b394)!="_mach_msg":
        raise mh.Error("unexpected loop words or mach_msg stub")
    seen=set(); states=set(); imports=set(); todo=[(0x79ec,())]
    while todo:
        a,stack=todo.pop()
        if (a,stack) in states:continue
        states.add((a,stack))
        seen.add(a)
        if len(stack)>16 or len(states)>10000:
            raise mh.Error("unexpected call depth or graph size")
        if a in stubs:
            name=stubs[a]
            if name not in SAFE_IMPORTS or not stack:
                raise mh.Error("unreviewed import transfer "+name)
            imports.add(name)
            todo.append((stack[-1],stack[:-1]))
            continue
        if not any(lo<=a<hi for lo,hi in plan.RANGES) or a%4:
            raise mh.Error("unreviewed reachable code 0x%08x"%a)
        w=word(a)
        if w==0:continue
        if w==0x4d9d0020 and a in (0x208c,0x6f0c):
            # Conditional return on an unknown ID. Fallthrough must stop.
            if not stack or stack[-1]!={0x208c:0x93bc,0x6f0c:0x93e8}[a] or word(a+4)!=0:
                raise mh.Error("unexpected ID test return or fallthrough")
            todo.extend([(stack[-1],stack[:-1]),(a+4,stack)])
            continue
        if w==0x4e800020:
            if not stack or stack[-1]==0x7ba0:
                raise mh.Error("unexpected return from top level or receive routine")
            todo.append((stack[-1],stack[:-1]))
            continue
        op=w>>26
        if op==18:
            target=fm.signed(w&0x03fffffc,26)+(0 if w&2 else a)
            todo.append((target,stack+(a+4,) if w&1 else stack))
        elif op==16:
            if w&1:raise mh.Error("unexpected conditional call")
            target=fm.signed(w&0xfffc,16)+(0 if w&2 else a)
            todo.extend([(target,stack),(a+4,stack)])
        elif op==17 or (op==19 and ((w>>1)&1023) in (16,50,528)):
            raise mh.Error("unexpected indirect branch or syscall at 0x%08x"%a)
        else:todo.append((a+4,stack))
    if not set(REQUIRED).issubset(seen) or (0x7ae0,(0x7ba0,)) not in states:
        raise mh.Error("expected diagnostic milestones absent from graph")
    if (0x7c34,(0x7ba0,0xa06c)) not in states or stubs.get(0x1b3b4)!="_mach_port_allocate":
        raise mh.Error("reply port allocation path changed")
    if seen.intersection((0x7ac4,0x7ac8,0x157a0,0x11d08,0x19da0,0xa1f4,0x7acc,0x7ad0,0x7ad4,0x7ad8,0x7adc,
                          0x93dc,0x9408,0x66a8,0xa2f4,0xa388,0xa42c)):
        raise mh.Error("unintended old stop, dispatch or service path")
    if imports!=SAFE_IMPORTS:
        raise mh.Error("reachable import set differs from reviewed report")
    fm.out("Socket through checkpoint: %d addresses, %d call states."%(len(seen),len(states)))
    fm.out("Reachable imports: "+", ".join(sorted(imports)))
    return seen

def build(blob):
    _,im,sub,_=mh.inspect(blob,2)
    if sub!=0:raise mh.Error("baseline is not generic PPC")
    stubs=prev.stub_symbols(im)
    edits=[]
    for addr,old,new in plan.EDITS:
        if im.word(addr)!=old or not im.section(addr,True):
            raise mh.Error("verified checkpoint differs at 0x%08x"%addr)
        off=im.vm_offset(addr,4)
        edits.append((off,struct.pack(">I",old),struct.pack(">I",new),"private series diagnostic"))
        fm.out("Edit 0x%08x %08x -> %08x"%(addr,old,new))
    result=mh.apply_header(blob,edits)
    _,after,sub2,_=mh.inspect(result,2)
    if sub2!=0 or prev.checkpoint_points(im)!=prev.checkpoint_points(after):
        raise mh.Error("startup layout changed")
    if any(after.word(addr)!=new for addr,old,new in plan.EDITS):
        raise mh.Error("edit verification failed")
    # Preserve previous boundary traps, except only the explicitly amended
    # marker branch. Original local IPC and both PID1-only paths remain stopped.
    for addr in prev.TRAPS:
        if after.word(addr)!=0:raise mh.Error("inherited trap missing")
    if after.word(0x79ec)!=0x60000000 or after.word(0x11d08)!=0:
        raise mh.Error("IPC/dispatch guards missing")
    if after.word(0x7ae0)!=0 or after.word(0xa3e0)!=0x3fa00300:
        raise mh.Error("final checkpoint differs")
    restore=[(off,new,old,label) for off,old,new,label in edits]
    if mh.apply_header(result,restore)!=blob:
        raise mh.Error("changed bytes outside loopback plan")
    if after.word(0xa304)!=0x4bfff09d or after.word(0xa2dc)!=0x7fe2602e:
        raise mh.Error("fixed handler call or table load changed")
    for addr in (0x2090,0x6f10,0x93c4,0x93f0,0x665c,0x7ad4,0x7ad8,0x7adc,0xa060,0xa080):
        if after.word(addr)!=0:raise mh.Error("service or previous stop changed")
    graph_check(after.word,stubs)
    fm.out("Series checkpoint SHA256 "+mh.sha(result))
    return result

def prepare(root,output,check):
    root=os.path.realpath(root);output=os.path.realpath(output)
    if root!="/Volumes/SorbetG3-Test" or not os.path.isdir(root):
        raise mh.Error("use exact external test volume")
    if output==root or output.startswith(root+os.sep):raise mh.Error("output must be on G4 internal volume")
    if check:
        if not os.path.isdir(output):raise mh.Error("missing generated folder")
    elif os.path.lexists(output):raise mh.Error("output exists; refusing overwrite")
    inputs={}
    for name,expected in FILES:
        path=fm.within(root,name)
        if os.path.islink(os.path.join(root,name)):raise mh.Error("unexpected symlink "+name)
        blob=mh.read_blob(path)
        if mh.sha(blob)!=expected:raise mh.Error("baseline hash mismatch "+name)
        inputs[name]=(path,blob)
        fm.out("Verified "+name)
    prev.load_original(root,prev.LAUNCHD);prev.load_original(root,prev.BSM)
    src,blob=inputs[STAGE+"/launchd-checkpoint"]
    mod=build(blob)
    bsm=inputs[STAGE+"/libbsm.dylib"][1]
    if not check:os.mkdir(output)
    for name,data in (("launchd-checkpoint",mod),("libbsm.dylib",bsm)):
        path=os.path.join(output,name)
        if check:
            if os.path.islink(path) or mh.read_blob(path)!=data:raise mh.Error("generated copy differs "+name)
        else:prev.write_new(path,data)
    for path,blob in inputs.values():
        if mh.read_blob(path)!=blob:raise mh.Error("source changed during preparation")
    fm.out("Verification complete." if check else "Preparation complete.")

def main():
    try:
        opts,args=getopt.getopt(sys.argv[1:],"",["root=","output=","check"])
        d=dict(opts)
        if args or "--root" not in d or "--output" not in d:raise mh.Error("provide --root and --output")
        prepare(d["--root"],d["--output"],"--check" in d)
    except (IOError,OSError,mh.Error,fm.FormatError,ValueError,struct.error):
        fm.out("ERROR: "+str(sys.exc_info()[1]));return 1
    return 0
if __name__=="__main__":sys.exit(main())
