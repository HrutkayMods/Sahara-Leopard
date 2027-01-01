"""Synthetic Mach-O fixtures only. Run under Python 3."""
import hashlib,struct,unittest
import boot1500 as m

def ints(*words):
    return struct.pack(">%dI"%len(words),*words)

def fixture(sub=10,kind=2,words=(0x60000000,),dep=b"/usr/lib/libSystem.B.dylib"):
    tail=(dep+b"\0")
    tail+=bytes((-len(tail))%4)
    lib=ints(12,24+len(tail),24,0,0,0)+tail
    start=28+124+len(lib)
    n=4*len(words)
    seg=ints(1,124)+m.field("__TEXT")+ints(4096,start+n,0,start+n,5,5,1,0)
    sec=m.field("__text")+m.field("__TEXT")+ints(4096+start,n,start,2,0,0,0,0,0)
    return ints(0xfeedface,18,sub,kind,2,124+len(lib),0)+seg+sec+lib+ints(*words)

def fat(raw,sub=10):
    return ints(0xcafebabe,1,18,sub,32,len(raw),2,0)+raw

class Helpers(unittest.TestCase):
    def test_01_settings(self):self.assertEqual(m.result1500([False,True,False],True,False),(2,("preen","remount requested")))
    def test_02_both_fail(self):self.assertEqual(m.result1500([],False,False)[1],("preen","forced","halt requested"))
    def test_03_retry(self):self.assertEqual(m.result1500([],False,True)[1][-1],"remount requested")
    def test_04_unknown(self):self.assertRaises(m.Stop,m.result1500,[],None,False)
    def test_05_path(self):self.assertEqual(m.search1500("fsck"),["usr/bin/fsck","bin/fsck","usr/sbin/fsck","sbin/fsck"])
    def test_06_traversal(self):self.assertRaises(m.Stop,m.search1500,"../fsck")
    def test_07_sysctl(self):self.assertIn("usr/sbin/sysctl",m.search1500("sysctl"))
    def test_08_thin(self):self.assertEqual(m.inventory1500(fixture(),2)[0],10)
    def test_09_generic(self):self.assertEqual(m.inventory1500(fixture(0),2)[0],0)
    def test_10_universal(self):self.assertEqual(m.inventory1500(fat(fixture()),2),m.inventory1500(fixture(),2))
    def test_11_sub_mismatch(self):self.assertRaises(m.Stop,m.inventory1500,fat(fixture(),0),2)
    def test_12_digest(self):self.assertEqual(m.inventory1500(fat(fixture()),2)[1],hashlib.sha256(fixture()).hexdigest())
    def test_13_link(self):self.assertEqual(m.inventory1500(fixture(),2)[2],[m.SYSTEM])
    def test_14_kind(self):self.assertRaises(m.Stop,m.inventory1500,fixture(),6)
    def test_15_dylib(self):self.assertEqual(m.inventory1500(fixture(0,6),6)[0],0)
    def test_16_loader(self):self.assertEqual(m.inventory1500(fixture(0,7),7)[0],0)
    def test_17_short(self):self.assertRaises(m.Stop,m.inventory1500,fixture()[:30],2)
    def test_18_bad_magic(self):self.assertRaises(m.Stop,m.inventory1500,bytes(64),2)
    def test_19_bad_name(self):self.assertEqual(m.inventory1500(fixture(dep=b'/tmp/\nabc'),2)[2],['<unresolved>'])
    def test_20_long_name(self):self.assertEqual(m.inventory1500(fixture(dep=b'a'*161),2)[2],['<unresolved>'])
    def test_21_scalar(self):self.assertEqual(m.tags1500(fixture(),2),(0,0))
    def test_22_vector(self):self.assertEqual(m.tags1500(fixture(words=(0x100004c4,0x7c0001ce)),2),(2,0))
    def test_23_save(self):self.assertEqual(m.tags1500(fixture(words=(0x7c0042a6,0x7c0043a6)),2),(0,2))
    def test_24_short_text(self):self.assertRaises(m.Stop,m.tags1500,fixture()[:-1],2)
    def test_25_bad_slice(self):self.assertRaises(m.Stop,m.inventory1500,fat(fixture())[:-1],2)
