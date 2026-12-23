"""Offline tests only. Use Python 3 with synthetic inputs."""
import os, struct, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
import startup140 as s

def image(sub, kind=2, deps=None):
    if deps is None:
        deps=[s.LOADER,s.BSM,s.GCC,s.SYSTEM]
    cmds=[]
    for dep in deps:
        tag,off=(14,12) if dep==s.LOADER else (12,24)
        size=(off+len(dep)+4)&~3
        cmds.append(struct.pack(">3I",tag,size,off).ljust(off,b"\0")+dep.encode().ljust(size-off,b"\0"))
    if not cmds:
        cmds=[struct.pack(">II",99,8)]
    raw=b"".join(cmds)
    return struct.pack(">7I",0xfeedface,18,sub,kind,len(cmds),len(raw),0)+raw

def universal(data,sub=10):
    return struct.pack(">7I",0xcafebabe,1,18,sub,32,len(data),2)+b"\0"*4+data

class Subtype(unittest.TestCase):
    def setUp(self):
        self.loader=image(10,7,[])+b"\0@(#)PROGRAM:dyld  PROJECT:dyld-97.1\n\0incompatible cpu-subtype\0"
        self.orig=universal(image(10)+b"A")
        self.check=image(0)+b"B"

    def test_row(self):
        for n in (0,9):
            self.assertEqual(s.model(n),"listed")
        for n in (10,11,100,0x80000009):
            self.assertEqual(s.model(n),"excluded")

    def test_pair(self):
        self.assertEqual(s.compare_images(self.orig,self.check,self.loader),(10,0,1))

    def test_header_only(self):
        self.assertRaises(s.Stop,s.compare_images,self.orig,image(0)+b"A",self.loader)

    def test_dependencies(self):
        self.assertRaises(s.Stop,s.compare_images,self.orig,self.check.replace(b"libbsm",b"libxyz"),self.loader)

    def test_loader(self):
        for value in (self.loader[:-5],self.loader.replace(b"97.1",b"97.2"),image(10)):
            self.assertRaises(s.Stop,s.compare_images,self.orig,self.check,value)

    def test_architecture(self):
        for value in [universal(image(9)),image(0)[:20],universal(image(10))[:-1]]:
            self.assertRaises(s.Stop,s.header,value,2)

    def test_armed_or_interrupted(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,"ROOT",root):
            d=Path(root)/"sbin"
            d.mkdir()
            for name in ("Sahara-130-saved-supervisor","Sahara-130-staging"):
                f=d/name
                f.touch()
                with patch.object(s,"baseline") as check:
                    self.assertRaises(s.Stop,s.restored,d.stat().st_dev)
                    check.assert_not_called()
                f.unlink()

    def test_link(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,"ROOT",root):
            f=Path(root)/"data"
            f.write_bytes(b"a")
            (Path(root)/"link").symlink_to(f)
            self.assertRaises(s.Stop,s.open_input,"link",f.stat().st_dev,100)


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
    return s.paths(data(words),2)[1]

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
    def test_entry_initializer(self):
        row=s.paths(universal(data([XOR,RET,LOAD,RET],8)),2)
        self.assertEqual(row[1][1],(1,0,0,0))
        self.assertEqual(row[3][1],(0,1,0,0))
        self.assertEqual(row[4],0)
    def test_outside_init(self):
        row=s.paths(data([RET],24),2)
        self.assertEqual((row[2],row[3][0],row[4]),(1,0,1))
    def test_entry_check(self):
        for a in [-4,1,4]:
            self.assertRaises(s.Stop,s.paths,data([RET],entry=a),2)
        self.assertRaises(s.Stop,s.paths,data([RET],flavor=2),2)
    def test_invalid_section(self):
        raw=data([XOR,RET])
        for blob in [raw[:-1],raw.replace(b"__text",b"__data")]:
            self.assertRaises(s.Stop,s.paths,blob,2)
    def test_skip_data(self):
        self.assertEqual(s.paths(data([RET])+struct.pack(">I",XOR),2)[0][2:],(0,0,0,0))
    def test_no_double_count(self):
        self.assertEqual(visit(0x41820008,0x60000000,XOR,RET)[1][0],1)

def first(*words):
    return s.paths(data(words),2)[5]

class First(unittest.TestCase):
    def test_stores_after_clear(self):
        self.assertEqual(first(XOR,0x38600000,STORE,0x90010004,STORE,RET),((1,0,0,0),1,1,2))
    def test_distinct_input(self):
        self.assertEqual(first(XOR|(1<<11),STORE,RET),((1,0,0,0),0,0,0))
    def test_distinct_output(self):
        self.assertEqual(first(XOR|(2<<21),STORE,RET),((1,0,0,0),1,0,0))
    def test_registers(self):
        self.assertEqual(first(XOR|(5<<21)|(3<<16)|(3<<11),STORE|(5<<21),RET)[1:],(1,1,1))
    def test_two_first(self):
        self.assertEqual(first(0x4182000c,XOR,RET,LOAD,STORE,RET)[0],(1,1,0,0))
    def test_branch_into_store(self):
        self.assertEqual(first(0x41820008,XOR,STORE,RET),((1,0,1,0),1,1,1))
    def test_no_branch_crossing(self):
        self.assertEqual(first(XOR,0x48000004,STORE,RET)[1:],(1,0,0))
    def test_other_and_load(self):
        self.assertEqual(first(0x10000000,XOR,STORE)[0],(0,0,0,1))
        self.assertEqual(first(LOAD,XOR,STORE)[0],(0,1,0,0))
    def test_window_limit(self):
        self.assertEqual(first(XOR,*([0x38600000]*15+[STORE,STORE,RET]))[-1],1)
    def test_split_roots(self):
        row=s.paths(data([LOAD,RET,STORE,RET],8),2)
        self.assertEqual(row[5][0],(0,1,0,0))
        self.assertEqual(row[6][0],(0,0,1,0))
    def test_empty(self):
        self.assertEqual(first(RET,XOR,STORE),((0,0,0,0),0,0,0))
    def test_call_continuation(self):
        self.assertEqual(first(0x4800000d,LOAD,RET,STORE,RET)[0],(0,1,1,0))

def li(reg,value):
    return 0x38000000|(reg<<21)|(value&65535)

def vector_store(a,b):
    return STORE|(a<<16)|(b<<11)

def form(offsets):
    words=[XOR]
    for delta in offsets:
        words.extend([li(0,delta),vector_store(9,0)])
    return words

def groups(words):
    return s.paths(data(words+[RET]),2)[7]

class Blocks(unittest.TestCase):
    def test_model(self):
        self.assertEqual(s.verify_model(),128)
    def test_permutations(self):
        import itertools
        for order in itertools.permutations([0,16,32,48]):
            self.assertEqual(groups(form(order)),("block",))
    def test_base_zero(self):
        self.assertEqual(groups([XOR,vector_store(0,9)]+form([16,48,32])[1:]),("block",))
    def test_distinct_bases(self):
        words=form([0,16,32,48])
        words[-1]=vector_store(8,0)
        self.assertEqual(groups(words),("unresolved",))
    def test_unknown(self):
        self.assertEqual(groups([XOR,vector_store(9,0)]),("unresolved",))
        self.assertEqual(groups([XOR,li(0,16),0x81210004,vector_store(9,0)]),("unresolved",))
    def test_signed_addition(self):
        self.assertEqual(groups([XOR,li(0,-16),0x39090010,vector_store(8,0)]+form([16,32,48])[1:]),("block",))
    def test_bad_intervals(self):
        for seq in [[0,16,32,32],[0,16,32,64],[0,16,32],[-16,0,16,32]]:
            self.assertEqual(groups(form(seq)),("other",))
    def test_jump(self):
        self.assertEqual(groups([XOR,0x48000004]+form([0,16,32,48])[1:]),())
    def test_absolute(self):
        self.assertEqual(groups([XOR,li(9,48),vector_store(0,9)]),("unresolved",))
    def test_orphan(self):
        self.assertEqual(groups([STORE,XOR,STORE]),())


class OldTuple(tuple):
    def __getattribute__(self,name):
        if name in ("count","index"):
            raise AttributeError(name)
        return tuple.__getattribute__(self,name)

class Report(unittest.TestCase):
    def test_original(self):
        groups=OldTuple(("block","block"))
        self.assertEqual(s.group_report("sbin/launchd.original",groups),
            "/sbin/launchd.original: groups 2, 64-byte shapes 2, other 0, unresolved 0.")
    def test_mixed(self):
        self.assertEqual(s.group_report("bin/sh",OldTuple(("other","unresolved","other"))),
            "/bin/sh: groups 3, 64-byte shapes 0, other 2, unresolved 1.")
    def test_empty(self):
        self.assertEqual(s.group_report("demo",OldTuple()),
            "/demo: groups 0, 64-byte shapes 0, other 0, unresolved 0.")
    def test_invalid(self):
        self.assertRaises(s.Stop,s.group_report,"demo",OldTuple((None,)))


class Layout(unittest.TestCase):
    def test_base(self):
        self.assertEqual(s.describe(OldTuple((0,16,48,32))),(64,64,16,16,0,0))
    def test_shift(self):
        self.assertEqual(s.describe((16,32,48,64)),(64,64,16,0,0,0))
        self.assertEqual(s.describe((4,20,36,52)),(64,64,16,12,0,0))
    def test_negative(self):
        self.assertEqual(s.describe((-1,15,31,47)),(64,64,16,15,0,0))
    def test_overlap(self):
        self.assertEqual(s.describe((0,16,32,32)),(48,48,0,0,16,0))
    def test_gap(self):
        self.assertEqual(s.describe((0,16,48,64)),(64,64,0,0,0,16))
    def test_partial(self):
        self.assertEqual(s.describe((0,16,32,47)),(48,64,15,15,1,0))
    def test_redundant(self):
        self.assertEqual(s.describe((0,16,32,48,48)),(64,64,16,16,16,0))
    def test_empty_or_large(self):
        for offsets in ((),(0,)*17):
            self.assertRaises(s.Stop,s.describe,offsets)
    def test_sparse(self):
        self.assertEqual(s.replay([(-32768,0,0,32767),(0,16,48,32)]),64)
    def test_sequence(self):
        for offsets in [(48,16,32,0),(-16,0,16,32),(0,16,16)]:
            self.assertEqual(s.paths(data(form(offsets)+[RET]),2)[8],(offsets,))
    def test_unknown(self):
        self.assertEqual(s.paths(data([XOR,vector_store(9,0),RET]),2)[8],())
    def test_model_oracle(self):
        import random
        rng=random.Random(136)
        for i in range(200):
            seq=[rng.randrange(-80,80) for j in range(rng.randrange(1,10))]
            widths=[]
            stats=[0]*4
            for residue in range(16):
                addresses=set()
                for offset in seq:
                    start=(residue+offset)&~15
                    addresses.update(range(start,start+16))
                widths.append(len(addresses))
                gap=max(addresses)-min(addresses)+1!=len(addresses)
                stats[0]+=len(addresses)==64 and not gap
                stats[1]+=addresses==set(range(64))
                stats[2]+=len(addresses)<16*len(seq)
                stats[3]+=gap
            self.assertEqual(s.describe(seq),(min(widths),max(widths))+tuple(stats))


def extended(words):
    return s.paths(data(words),2)[9][0]

class Window(unittest.TestCase):
    def setUp(self):
        self.offsets=(64,176,80,96,112,128,144)
        self.prefix=form(self.offsets)+[li(3,1),li(2,2)]
    def test_late(self):
        row=extended(self.prefix+form([160])[1:]+[RET])
        self.assertEqual(row,(self.offsets,(160,),18,"control or system instruction",(),0))
    def test_no_transfer(self):
        for word in [0x48000004,0x41820004,RET,0x44000002]:
            self.assertEqual(extended(self.prefix+[word]+form([160])[1:])[1],())
    def test_other(self):
        self.assertEqual(extended(self.prefix+[0x60000000])[3],"other instruction")
        self.assertEqual(extended(self.prefix+[XOR])[3],"other vector pattern")
    def test_load_kills_base(self):
        self.assertEqual(extended(self.prefix+[0x81210004]+form([160])[1:])[3],"unresolved vector address")
    def test_new_base(self):
        self.assertEqual(extended(self.prefix+[li(0,160),vector_store(8,0)])[3],"different vector base")
    def test_limit(self):
        row=extended(self.prefix+[li(0,160)]*47+[vector_store(9,0),vector_store(9,0)])
        self.assertEqual(row[1:4],((160,),64,"64-word limit"))
    def test_end(self):
        self.assertEqual(extended(self.prefix)[3],"section end")
    def test_word16(self):
        row=extended(self.prefix[:15]+form([160])[1:])
        self.assertEqual(row[0:3],(self.offsets+(160,),(),16))
    def test_word17(self):
        row=extended(self.prefix[:16]+form([160])[1:])
        self.assertEqual(row[0:3],(self.offsets,(160,),17))
    def test_scalar(self):
        row=extended(self.prefix+[0x906900a0,0x906100a0,RET])
        self.assertEqual(row[4:],((160,),1))
    def test_zero_base(self):
        self.assertEqual(extended(self.prefix+[0x906000a0,RET])[4:],((),1))
    def test_coverage(self):
        self.assertEqual(s.block_coverage(self.offsets,()),(0,0,0))
        self.assertEqual(s.block_coverage(self.offsets+(160,),()),(16,0,0))
        self.assertEqual(s.block_coverage((159,),()),(15,0,0))
        self.assertEqual(s.block_coverage(self.offsets,(160,164,168,172)),(0,15,1))
    def test_changed_symbol(self):
        row=extended(self.prefix+[0x39290010]+form([144])[1:])
        self.assertEqual(row[1],(160,))
    def test_invalid(self):
        self.assertRaises(s.Stop,s.block_coverage,(),())
        self.assertRaises(s.Stop,s.block_coverage,(0,)*65,())

def section(where,words,loc=0):
    return where,struct.pack(">%dI"%len(words),*words),loc

class LoaderPaths(unittest.TestCase):
    def setUp(self):
        self.body=section(4096,[XOR,RET])
        self.inits=section(8192,[0x4bfff000,0x4bffeffc,STORE,RET],256)
        self.pair=[self.body,self.inits]
        self.roots=[8192,8196,8200,8204]

    def test_backward_jump(self):
        self.assertEqual(s.trace_sections(self.pair,[8192]),((2,1),(1,0,0,0),0,0))
    def test_union(self):
        n,hits,rows=s.loader_summary(self.pair,4096,self.roots)
        self.assertEqual((n,hits),(4,(0,0,1,0)))
        self.assertEqual(rows[-1],((2,4),(1,0,1,0),0,0))
        self.assertEqual(rows[1],rows[2])
    def test_forward_call(self):
        first=section(4096,[0x48001009,LOAD,RET])
        self.assertEqual(s.trace_sections([first,self.inits],[4096]),((3,2),(0,1,1,0),0,0))
    def test_gap(self):
        for w in (0x60000000,0x48000020):
            a=section(4096,[w])
            self.assertEqual(s.trace_sections([a,self.inits],[4096]),((1,0),(0,0,0,0),1,0))
    def test_cycle(self):
        pair=[section(4096,[0x48001000]),self.inits]
        self.assertEqual(s.trace_sections(pair,[4096]),((1,1),(0,0,0,0),0,0))
    def test_ctr(self):
        pair=[section(4096,[0x4e800420,LOAD]),self.inits]
        self.assertEqual(s.trace_sections(pair,[4096]),((1,0),(0,0,0,0),0,1))
    def test_bad_roots(self):
        for roots in ([],[4097],[4088],[4104],[8208]):
            self.assertRaises(s.Stop,s.trace_sections,self.pair,roots)
    def test_invalid_initializers(self):
        for roots in (self.roots[:3],[8192]*4,[4096]+self.roots[1:],self.roots[:3]+[8205]):
            self.assertRaises(s.Stop,s.loader_summary,self.pair,4096,roots)
    def test_overlaps(self):
        for second in (section(4100,[RET],256),section(8192,[RET],4)):
            self.assertRaises(s.Stop,s.check_sections,[self.body,second])
    def test_invalid_ranges(self):
        for obj in ((8192,b"",256),(8192,b"x",256),(8193,b"xxxx",256),
                    (8192,b"xxxx",3),(0xfffffffc,b"xxxxxxxx",256)):
            self.assertRaises(s.Stop,s.check_sections,[self.body,obj])
    def test_equivalent_walk(self):
        for words in ([0x48000005,RET],[0x41820008,LOAD,RET],[0x44000002,RET,RET],
                      [0x48000000],[0x4e800421,XOR,RET],[0x48000100],[0]):
            a=section(4096,words)
            sizes,hits,out,ind=s.trace_sections([a,self.inits],[4096])
            self.assertEqual((sizes[0],hits,out,ind),s.walk(a[1],a[0],[4096]))
    def test_missing_section(self):
        blob=bytearray(data([RET]))
        blob[15]=7
        self.assertRaises(s.Stop,s.paths,bytes(blob),7)
    def test_extended_shell(self):
        win=s.WINDOWS["bin/sh"][1]
        self.assertEqual(s.describe(win[0]+win[1]),(128,128,0,0,0,0))
        self.assertEqual(s.replay([win[0]+win[1]]),32)

def utility(sub=0,deps=None,words=None,init=False):
    # Append synthetic load commands to an existing test header.
    if deps is None:
        deps=[s.LOADER,s.SYSTEM]
    if words is None:
        words=[RET]
    head=image(sub,deps=deps)
    add=head[28:]
    n=struct.unpack_from(">I",head,16)[0]
    raw=bytearray(data(words,0 if init else None))
    old,sz=struct.unpack_from(">II",raw,16)
    start=28+sz
    def bump(pos,amount):
        struct.pack_into(">I",raw,pos,struct.unpack_from(">I",raw,pos)[0]+amount)
    struct.pack_into(">I",raw,8,sub)
    struct.pack_into(">II",raw,16,old+n,sz+len(add))
    for pos in (28+28,28+36):
        bump(pos,len(add))
    for i in range(1+int(init)):
        off=28+56+i*68
        bump(off+32,len(add))
        bump(off+40,len(add))
    bump(start-176+16,len(add))
    if init:
        bump(len(raw)-4,len(add))
    return bytes(raw[:start])+add+bytes(raw[start:])

class Controls(unittest.TestCase):
    def setUp(self):
        self.a,self.b,self.c=s.CONTROLS[:3]
        self.x=s.candidate(utility())
        self.y=s.candidate(utility(10))
    def test_valid(self):
        self.assertEqual(self.x[:7],(0,'thin',1,0,0,(s.LOADER,s.SYSTEM),'eligible'))
        self.assertEqual(len(self.x[7]),64)
    def test_positive(self):
        for sub in [0,9]:
            x=s.candidate(utility(sub))
            self.assertEqual(s.match_controls({self.a:x,self.b:self.y}),[(2,self.a,self.b)])
    def test_smallest(self):
        z=s.candidate(utility(10,words=[0x60000000,RET]))
        self.assertEqual(s.match_controls({self.a:self.x,self.b:z,self.c:self.y})[0],(2,self.a,self.c))
    def test_skips(self):
        for x in [s.candidate(utility(8)),self.y,None]:
            self.assertFalse(s.match_controls({self.a:x,self.b:self.y}))
    def test_format(self):
        y=s.candidate(universal(utility(10)))
        self.assertFalse(s.match_controls({self.a:self.x,self.b:y}))
        x=s.candidate(universal(utility(),0))
        self.assertTrue(s.match_controls({self.a:x,self.b:y}))
    def test_different_requests(self):
        y=s.candidate(utility(10,[s.LOADER,s.GCC,s.SYSTEM]))
        self.assertEqual(y[6],"eligible")
        self.assertFalse(s.match_controls({self.a:self.x,self.b:y}))
    def test_libraries(self):
        for names in ([s.SYSTEM],[s.LOADER,s.BSM,s.SYSTEM],[s.LOADER,s.SYSTEM,s.SYSTEM],
                      [s.LOADER,s.GCC],[s.LOADER,s.SYSTEM,"/unknown"],[s.LOADER]*2+[s.SYSTEM]):
            self.assertEqual(s.candidate(utility(0,names))[6],"other load requests")
    def test_initializer(self):
        self.assertEqual(s.candidate(utility(init=True))[6],"initializer pointers")
    def test_unreachable_word(self):
        for w in [LOAD,STORE,XOR,0x10000000]:
            self.assertEqual(s.candidate(utility(words=[RET,w]))[6],"selected patterns")
    def test_info_not_control(self):
        self.assertFalse(s.match_controls({self.a:self.x,s.INFO:self.y}))
    def test_only_fixed_names(self):
        self.assertRaises(s.Stop,s.inspect_candidate,"../usr/bin/true",0)
    def test_files(self):
        with tempfile.TemporaryDirectory() as root,patch.object(s,"ROOT",root):
            d=Path(root)
            dev=d.stat().st_dev
            t=d/self.a
            t.parent.mkdir(parents=True)
            self.assertEqual(s.inspect_candidate(self.a,dev),(None,"missing",None))
            t.write_bytes(utility())
            t.chmod(0o755)
            self.assertEqual(s.inspect_candidate(self.a,dev)[0],self.x)
            (d/self.b).symlink_to(t)
            self.assertIsNone(s.inspect_candidate(self.b,dev)[0])
            self.assertIsNone(s.inspect_candidate(self.a,dev+1)[0])
            t.chmod(0o777)
            self.assertEqual(s.inspect_candidate(self.a,dev)[1],"permissions skipped")
            t.chmod(0o755)
            t.write_bytes(b"")
            self.assertEqual(s.inspect_candidate(self.a,dev)[1],"size skipped")
            t.write_bytes(b"non-Mach-O file")
            self.assertIn("unsupported",s.inspect_candidate(self.a,dev)[1])
    def test_name_redaction(self):
        from contextlib import redirect_stdout
        import io
        hidden="/private/sample"
        record=s.candidate(utility(deps=[s.LOADER,hidden]))
        out=io.StringIO()
        with redirect_stdout(out):
            s.show_controls({self.a:record},dict((n,"missing") for n in s.CANDIDATES))
        self.assertNotIn(hidden,out.getvalue())
        self.assertIn("No matching pair",out.getvalue())

def baseline140():
    return dict((name,(10,'universal',size,0,0,(s.LOADER,s.GCC,s.SYSTEM),'eligible','dummy'))
                for name,size in zip(s.CANDIDATES,(35,35,188,124,146,81,798,257,2232)))

BASH_DEPS=[s.LOADER,"/usr/lib/libncurses.5.4.dylib","/usr/lib/libiconv.2.dylib",s.SYSTEM]

class Compare(unittest.TestCase):
    def test_g4_record(self):
        s.check_controls(baseline140())
    def test_utility_lost(self):
        for name in s.CANDIDATES:
            rows=baseline140()
            del rows[name]
            self.assertRaises(s.Stop,s.check_controls,rows)
    def test_changed_utility(self):
        for i,v in enumerate((0,'thin',187,1,1,(s.LOADER,s.SYSTEM),'rejected')):
            rows=baseline140()
            old=rows["bin/echo"]
            rows["bin/echo"]=old[:i]+(v,)+old[i+1:]
            self.assertRaises(s.Stop,s.check_controls,rows)
    def test_bash(self):
        blob=utility(0,BASH_DEPS)
        self.assertEqual(s.check_bash(blob),s.hashlib.sha256(blob).hexdigest())
    def test_wrong_bash(self):
        for blob in (utility(10,BASH_DEPS),utility(0,BASH_DEPS[:-1]),utility(0,BASH_DEPS+['/extra'])):
            self.assertRaises(s.Stop,s.check_bash,blob)
    def test_probe_command(self):
        import subprocess
        result=subprocess.check_output(["/bin/bash","--noprofile","--norc","-c",
                    "/bin/bash -c 'echo S140-A'; echo A=$?; /bin/echo S140-B; echo B=$?"],
                    env={"LC_ALL":"C","PATH":"/usr/bin:/bin"})
        self.assertEqual(result,b"S140-A\nA=0\nS140-B\nB=0\n")
    def test_failure_status(self):
        import subprocess
        result=subprocess.check_output(["/bin/bash","-c","(exit 42); echo B=$?"],
                    env={"LC_ALL":"C","PATH":"/usr/bin:/bin"})
        self.assertEqual(result,b"B=42\n")

if __name__=="__main__":
    unittest.main()
