#!/usr/bin/env python
# Prepare isolated diagnostic from the exact hardware-passed 0.36 binary.
# Python 2.5+, source files untouched.
import os,sys,struct,getopt
import faultmap as fm
import macho_headers as mh
import baseline as prev
import plan_71 as plan

STAGE="s36"
FILES=(
 ("s36/launchd-checkpoint","6fe9f2cb9938a0f9ecb74c4501d5ddd9b61138fbb918eac2859cf839ebf43e58"),
 ("s36/libbsm.dylib","cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c"),
 ("SaharaMount24/mount","077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3"),
 ("SaharaMount24/libutil.dylib","c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b"))
SAFE_IMPORTS=set((
 "_mach_port_get_attributes","_vm_deallocate","_mach_port_get_set_status","_socket","_fcntl$UNIX2003","_getifaddrs","_freeifaddrs","_ioctl",
 "___error","_basename","_calloc","_free","_getpid","_getuid","_kevent",
 "_mach_port_allocate","_mach_port_move_member","_malloc","_memcpy",
 "_signal","_snprintf$LDBL128","_sprintf$LDBL128","_strcpy","_strdup",
 "_strlen"))
REPLY_RANGES = (
    (0x1e98,0x20a8),
    (0xb6e4,0xb7d4),
    (0xb7d8,0xb80c),
    (0xb80c,0xb990),
    (0x6efc,0x6f14),
    (0x93a0,0x9428),
    (0x6608,0x66c0),
)
RANGES = REPLY_RANGES + (
    (0x79ec,0x7a3c),
    (0x7a3c,0x7a68),
    (0x7a68,0x7a88),
    (0x7a88,0x7a98),
    (0x7b90,0x7bfc),
    (0x74c8,0x752c),
    (0x764c,0x7758),
    (0x00007a98,0x00007b90),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a43c),
)

BEFORE = "3af8ce5b16a1d04c5835d4a67d581e1ef9f0c20abf143253025d69241d013af3"
AFTER = "186b77e72063e9b374822eec972a74d2bbfdbc48e3bbc7456e0ea908e74204b3"
def digest(word,addresses):
    return mh.sha("".encode("ascii").join(struct.pack(">I",word(i)) for i in sorted(addresses)))

def graph_check(word,stubs):
    """Walk from the previous socket checkpoint. Model both condition
    outcomes, direct call/return pairs and Darwin's syscall return PCs.
    External functions are assumed to return. No indirect dispatch."""
    code,labels,syscalls=plan.generate()
    expected=((plan.SIGNAL,"_signal"),(plan.QUERY,"_mach_port_get_set_status"),
              (plan.ATTR,"_mach_port_get_attributes"),(plan.RELEASE,"_vm_deallocate"),
              (plan.MOVE,"_mach_port_move_member"),(plan.ALLOCATE,"_mach_port_allocate"))
    if digest(word,code)!=AFTER or any(stubs.get(a)!=v for a,v in expected):
        raise mh.Error("unexpected code digest or stub mapping")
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
        if not any(lo<=a<hi for lo,hi in RANGES) or a%4:
            raise mh.Error("unreviewed reachable code 0x%08x"%a)
        w=word(a)
        if w==0:continue
        if a==0x208c and w==0x4c9e0020:
            if not stack or stack[-1]!=0x93bc:raise mh.Error("internal lookup caller")
            todo.extend([(stack[-1],stack[:-1]),(a+4,stack)])
            continue
        if w==0x4d9d0020 and a==0x6f0c:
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
        if op==17:
            if w!=0x44000002 or a not in syscalls:
                raise mh.Error("unexpected syscall")
            n=syscalls[a]
            if n==1:continue
            if n in (2,7):todo.append((a+4,stack))
            todo.append((a+8,stack))
            continue
        if op==18:
            target=fm.signed(w&0x03fffffc,26)+(0 if w&2 else a)
            todo.append((target,stack+(a+4,) if w&1 else stack))
        elif op==16:
            if w&1:raise mh.Error("unexpected conditional call")
            target=fm.signed(w&0xfffc,16)+(0 if w&2 else a)
            todo.extend([(target,stack),(a+4,stack)])
        elif op==19 and ((w>>1)&1023) in (16,50,528):
            raise mh.Error("unexpected indirect branch or syscall at 0x%08x"%a)
        else:todo.append((a+4,stack))

    if set(k for pc,k in states if pc==labels["receive"] and k[-1:]==(0xb65c,))!=set([(0x7ba0,0xb65c)]):
        raise mh.Error("unexpected isolation receive caller")
    for dest,ret in ((plan.MOVE,0x15564),(plan.QUERY,0x1558c),(plan.RELEASE,0x156d0),(plan.ATTR,0x15a7c)):
        if set(k for pc,k in states if pc==dest and k[-1:]==(ret,))!=set([(0x7ba0,ret)]):
            raise mh.Error("unexpected rejoin call frame")
    for helper,ret in (("send",0x15790),("receive",0x15744),("receive",0x1553c)):
        if set(k for pc,k in states if pc==labels[helper] and k[-1:]==(ret,))!=set([(0x7ba0,ret)]):
            raise mh.Error("unexpected post-rejoin caller")
    if imports!=SAFE_IMPORTS:
        raise mh.Error("unexpected imports "+str(sorted(imports.symmetric_difference(SAFE_IMPORTS))))
    if not set(labels.values()).union(syscalls).union((0x7b9c,0x93a0,0x208c,0x2090,0x93dc,0x1fbc,0x2060,0x1f44,0x1f88,0xb844,0xb908,0xb948,0xb978,0x6f0c,0x6608,0x6678,0x66bc,0x7a98,0x7ab8)).issubset(seen):
        raise mh.Error("incomplete path")
    # The only paths to allocation and move in the diagnostic detour
    # must be in the parent frame. The initial status and release are inside the MIG call.
    for name in labels:
        if name.startswith(("direct_","isolation_","rejoin_","delivery_","pair_","depth_","queued_")) or name=="restore_request":
            if set(k for pc,k in states if pc==labels[name])!=set([(0x7ba0,)]):
                raise mh.Error("unexpected pre-receive depth frame")
    for a in (labels["detach"],labels["recheck"],labels["request_empty"],
              labels["detach_failure"],labels["recheck_failure"],labels["nonempty_set"],
              0xb634,0xb694,labels["probe_empty"],labels["probe_result"],labels["reply_ready"],
              labels["child_result"],labels["unexpected_message"],labels["probe_error"],
              labels["idle_setup"],0xb724,0xb774,labels["resume"],labels["query_failure"],labels["more_failures"]):
        if set(k for pc,k in states if pc==a)!=set([(0x7ba0,)]):
            raise mh.Error("wrong parent call path")
    for a in (0xb844,0xb908,0xb948,labels["send_token"],labels["receive_token"],
              labels["token_failure"],labels["after_first"],labels["decide"],labels["initial"],
              labels["second"],labels["refill_check"],labels["send_prepared"],labels["parity"],
              labels["phase_route"],labels["advance"],labels["intermediate"],labels["drained"]):
        if set(k for pc,k in states if pc==a)!=set([(0x7ba0,labels["after_handler"],0x2064,0x1f8c)]):
            raise mh.Error("wrong handler call path")
    for target,origin in ((labels["queued_moved"],0xb644),(labels["recheck"],0x158a0),(labels["detach"],(0xa400,0x15884)),(labels["request_empty"],0x74fc),
                          (labels["queued_clear"],(0x15658,0x15880)),(labels["queued_rechecked"],0xb6ac),
                          (labels["queued_check_phase"],0x15b10),(labels["queued_removed"],0x158b0),(labels["queued_sent"],0xb650),
                          (labels["queued_before"],0x15ad0),(labels["queued_after"],0x15ad8),
                          (labels["queued_id_checked"],0x8b40),(labels["queued_zero_checked"],0x15168),
                          (labels["queued_probe_setup"],0x157a8),(labels["direct_probe"],0x157c0),
                          (labels["queued_empty"],0x157b8),(labels["queued_isolate"],(0x15acc,0x15170)),(labels["isolation_probe"],0x15ae4),
                          (labels["queued_done"],0x8b54),(labels["direct_send"],(0x15adc,0x157d0)),(labels["direct_sent"],0xb5dc),
                          (labels["queued_probe_checked"],0xb668),(labels["queued_direct"],(0x1542c,0x15174)),(labels["queued_pre_receive"],0x158ac),
                          (labels["direct_ready"],0x15438),(labels["isolation_data"],0xb65c),
                          (labels["isolation_error"],0xb664),(labels["direct_header"],0x76dc),(labels["direct_id"],0x7690),
                          (labels["rejoin_move"],(0x15aec,0x15b14)),(labels["rejoin_release"],0x155c0),
                          (labels["rejoin_phase"],0x156d8),(labels["rejoin_confirm"],0x157f4),
                          (labels["rejoin_query"],(0x15150,0x1584c,0x15860)),(labels["pair_begin"],0x15158),(labels["pair_send"],(0x158fc,0x159b4)),
                          (labels["delivery_send"],(0x158ec,0x157e0)),(labels["pair_sent"],0x15804),
                          (labels["depth_route"],0x158f4),(labels["depth_query"],0x15a0c),
                          (labels["depth_check"],0x15a84),(labels["depth_error"],0x15a80),
                          (labels["depth_width"],0x15bb8),(labels["depth_long"],0x156f4),(labels["depth_mismatch"],0x15bc4),(labels["depth_count"],0x15820),
                          (labels["queued_mismatch"],0x15824),(labels["depth_classify"],0x15b1c),(labels["queued_side"],0x15b24),(labels["queued_count_error"],0x158c0),(labels["depth_sentinel"],0x15704),
                          (labels["depth_reset"],(0x159c4,0x1597c,0x155c8,0x15af4,0x15434,0x157b0,0x15818,0x15870,0x158bc)),
                          (labels["depth_dispatch"],0x15840),(labels["depth_next"],0x15160),
                          (labels["depth_after"],0x15964),(labels["pair_read"],(0x159f4,0x15014,0x1582c)),(labels["delivery_receive"],0x1596c),
                          (labels["pair_advance"],0x15968),(labels["pair_checked"],0x157ec),(labels["pair_drain"],(0x15010,0x15834)),
                          (labels["delivery_timeout"],0x15974),
                          (labels["delivery_bits"],0x15744),(labels["delivery_ports"],0x150b0),
                          (labels["delivery_id"],0x15210),(labels["delivery_empty"],0x15540),
                          (labels["queued_member"],0x15178),(labels["queued_released"],0x1515c),
                          (labels["rejoin_select"],0x15868),(labels["depth_finish"],0x15838),
                          (labels["delivery_again"],0x157c8),(labels["delivery_checked"],0x15530),
                          (labels["delivery_drained"],0x1564c),(labels["delivery_sent"],0x15794),
                          (labels["delivery_consumed"],0x157e8),(labels["delivery_complete"],(0x157f8,0x157cc,0x1580c,0x15898)),
                          (labels["depth_repeat"],0x15bcc),(labels["depth_earlier"],0x15828),
                          (labels["queued_checked"],0x15850),(labels["queued_finished"],0x1587c),
                          (labels["restore_request"],0x15888),(0xb6b0,0x7ab8),(plan.SUCCESS,0xb6b0)):
        branches=set()
        for address in seen:
            if address in stubs:continue
            ins=word(address)
            if ins>>26 not in (16,18):continue
            bits=26 if ins>>26==18 else 16
            if address+fm.signed(ins&((1<<bits)-4),bits)==target:
                branches.add(address)
        expected_origins=set(origin if isinstance(origin,tuple) else [origin])
        if branches!=expected_origins:raise mh.Error("unexpected cleanup branch")
    # The handler still skips all stops. Only the marker path reaches success.
    if (labels["depth_short"]!=0x156f8 or labels["depth_long"]!=0x15b18 or
        labels["depth_error"]!=0x15af8 or word(0x15bb4)!=0x2809000a or
        word(0x156f4)!=0x41810424 or word(0x156f8) or word(0x15b18) or word(0x15af8)):
        raise mh.Error("status width route differs")
    if (word(0x15174)!=0x418102c4 or word(0x15b10)!=0x4082fd98 or
        word(0x15430)!=0x3a80000b or word(0x158a8)!=0x2c14000b or
        word(0x158ac)!=0x4182000c or word(0x158b8)!=0x3a800003 or
        word(0x158bc)!=0x4800013c or word(0x15b24)!=0x4082fd9c or
        word(0x158c0)!=0x4180ffd0 or labels["queued_isolation_count_error"]!=0x158c4 or
        word(0x158c4)!=0 or
        word(0x158b0)!=0x48000224 or word(0xb67c)!=0x3800ffff or
        word(0xb680)!=0x9001006c):
        raise mh.Error("isolation membership check differs")
    if (word(0x1585c)!=0x3a800009 or word(0x15864)!=0x2c140009 or
        word(0x1586c)!=0x3aa00001 or word(0x15878)!=0x2c140009 or
        word(0xb640)!=0x2c140009 or word(0x15880)!=0x4181001c or
        word(0x15898)!=0x4182ff7c or word(0x1589c)!=0x93e10068 or
        word(0x15b20)!=0x2c14000a or labels["queued_move_count_error"]!=0x15b28 or
        word(0x15b28)!=0 or labels["queued_count_error"]!=0x15890 or
        word(0x15890)!=0):
        raise mh.Error("post-detach depth phase differs")
    if (labels["depth_post_count"]!=0x15708 or labels["depth_sentinel"]!=0x1570c or
        word(0x15708)!=0 or word(0x1570c)!=0 or word(0x15700)!=0x2c09ffff or
        word(0x15704)!=0x41820008 or word(0x1581c)!=0x2c140008):
        raise mh.Error("post-detach depth stop differs")
    if plan.SUCCESS!=0x158cc or word(0xb6b0)!=0x4800a21c or word(0x7ab8)!=0x41823bf8 or word(0xb6ac)!=0x4800a460 or word(0x9404)!=0x4bff8acc or word(plan.SUCCESS)!=0 or word(0x669c)!=0x48000014:
        raise mh.Error("unexpected final stop or handler path")
    if set(k for pc,k in states if pc in (plan.SUCCESS,0xb6b0))!=set([(0x7ba0,)]):
        raise mh.Error("unexpected success caller")
    if (0x7ba0,(0x7ba0,)) in states or seen.intersection((0x159b8,0x158c8,0x158b4,0x158a4,0x15894,0x1588c,0x15874,0x15018,0x15710,0x15900,0x15858,0x15854,0x15844,0x157fc,0x157d4,0x9408,0x66ac,0x66a8,0x66a4,0x66a0,0x7cd0,0x7ccc,0x7cc8,0x7cc4,0x7ad0,0x7acc,0x7510,0x7504,0x76b0,0x7a84,0x7ac4,0x7ae0,0x7ae4,0x157a0,0x11d08,0x19da0,0xa438,0x1e94,0xb6e0,0xb7d4,0xb8d8,0xa420,0xa424,0xa428,0xa42c,0xa430,0xa434,0xa43c)):
        raise mh.Error("unexpected service or old path")
    fm.out("Checked %d addresses, %d call states, %d syscall sites."%(len(seen),len(states),len(syscalls)))
    fm.out("Reachable imports "+", ".join(sorted(imports)))
    return seen

def build(blob):
    if mh.sha(blob)!=FILES[0][1]:raise mh.Error("expected 0.36 reference hash")
    _,im,sub,_=mh.inspect(blob,2)
    code,labels,sites=plan.generate()
    if sub!=0 or digest(im.word,code)!=BEFORE:
        raise mh.Error("expected 0.36 PPC32 loop and marker region")
    edits=[]
    for a in sorted(code):
        if not im.section(a,True) or im.section(a,True)[:2]!=("__TEXT","__text"):
            raise mh.Error("outside PPC text")
        if im.word(a)==code[a]:continue
        edits.append((im.vm_offset(a,4),struct.pack(">I",im.word(a)),struct.pack(">I",code[a]),"1.21 queue isolation"))
    if len(edits)!=503:raise mh.Error("unexpected 1.21 patch count")
    result=mh.apply_header(blob,edits)
    _,after,sub2,_=mh.inspect(result,2)
    if sub2!=0 or prev.checkpoint_points(im)!=prev.checkpoint_points(after):
        raise mh.Error("startup layout changed")
    if mh.apply_header(result,[(o,n,v,k) for o,v,n,k in edits])!=blob:
        raise mh.Error("changed bytes outside plan")
    if any(after.word(a)!=code[a] for a in code):
        raise mh.Error("instruction mismatch")
    for a in prev.TRAPS+(0x156f0,0x157a0,0x159b8,0x158c8,0x158b4,0x158a4,0x15894,0x1588c,0x15874,0x15018,0x15710,0x15900,0x15858,0x15854,0x15844,0x157fc,0x157d4,0x9408,0x66ac,0x66a8,0x66a4,0x66a0,0x7cd0,0x7ccc,0x7cc8,0x7cc4,0x7ad0,0x7acc,0x7510,0x7504,0x76b0,0x7a84,0x1e94,0xb6e0,0xb7d4,0xb8d8,0xa420,0xa424,0xa428,0xa42c,0xa430,0xa434,0xa438,0x6f10,0x665c,0x93f0,0x7ad4,0x7ad8,0x7adc,0x7ae0,0x7ae4,0x11d08):
        if after.word(a)!=0:raise mh.Error("missing guard at 0x%08x"%a)
    for a,word in ((0x79ec,0x60000000),(0x7b9c,0x48002395),(0x8d7c,0x3c800001),(0x8d80,0x388493a0),(0x8ac4,0x547bd1ba)):
        if after.word(a)!=word:raise mh.Error("unexpected setup at 0x%08x"%a)
    for a,v in ((0x22404,0x2078),(0x22408,0x21728),(0x2240c,0x2172a),
                (0x22410,36),(0x2241c,0x1e94),(0x22434,0x1f44),(0x22444,36),
                (0x1f88,0x48009885),(0xb844,0x4800fba1)):
        if after.word(a)!=v:raise mh.Error("MIG table or call differs at 0x%08x"%a)
    if mh.sha(result)!="d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081":
        raise mh.Error("result differs from the replayed 0.70 checkpoint")
    for a in (0x74f4,0x76ac,0x8b30,0xb5ac,0x765c,0x7a18,0x7ba0,0x1575c,0x15760,0x1571c,0x15090,0x151f4,0x15520,0x15644,0x158d0,0x15904,0x15b08,0x15b2c,0x940c,0x15550,0x156c0,0x7ac8,0x7ad0,0x7cc0,0x158e0,0x1595c,0x159a4,0x159ec,0x15a64,0x15bac,0x15714,0x15008,0x1501c,0x159c8,0x7cd4,0x15148,0x1517c,0x669c,0x66b0,0x15424,0x1543c,0x15bd0,0x15ac4,0x15afc,0x15980,0x155cc,0x1565c):
        if after.word(a)!=im.word(a):raise mh.Error("startup guard changed")
    graph_check(after.word,prev.stub_symbols(after))
    fm.out("Verified %d changed PPC words. ChildSharedStatus checkpoint SHA256 "%len(edits)+mh.sha(result))
    return result

def prepare(root,output,check):
    root=os.path.realpath(root);output=os.path.realpath(output)
    if root!="/Volumes/SorbetG3-Test" or not os.path.isdir(root):
        raise mh.Error("use exact external test volume")
    if output==root or output.startswith(root+os.sep):raise mh.Error("output must be on G4 internal volume")
    if check:
        if not os.path.isdir(output):raise mh.Error("missing generated folder")
    elif os.path.lexists(output):raise mh.Error("output exists; refusing overwrite")
    pkg=os.path.dirname(os.path.realpath(__file__))
    for name,h in (("c_121.sh","62cc9f72c5d479f3fe4ca1a74b8f48af64e7c8fd38e9345ece27c6f88108747e"),
                   ("expected-08-shell","4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9")):
        if mh.sha(mh.read_blob(os.path.join(pkg,name)))!=h:
            raise mh.Error("package file changed "+name)
    inputs={}
    for name,expected in FILES:
        path=fm.within(root,name)
        if path!=os.path.join(root,name):raise mh.Error("unexpected symlink "+name)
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
