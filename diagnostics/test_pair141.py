"""Host-side tests. No simulated result represents a hardware run."""
import contextlib,io,os,struct,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pair141 as p

def commands(blob):
    count,size=struct.unpack_from(">2I",blob,16)
    offset=28
    rows=[]
    for _ in range(count):
        command,n=struct.unpack_from(">II",blob,offset)
        if n<8 or n%4 or offset+n>28+size:
            raise ValueError
        rows.append((command,blob[offset:offset+n]))
        offset+=n
    if offset!=28+size:
        raise ValueError
    return rows

def simulate(blob):
    start=struct.unpack_from(">I",dict(commands(blob))[5],16)[0]-4096
    regs=[None]*32
    out=b""
    for ix in range(10):
        w=struct.unpack_from(">I",blob,start+4*ix)[0]
        if w>>26==14 and (w>>16)&31==0:
            regs[(w>>21)&31]=w&65535
        elif w==0x44000002 and regs[0]==4 and regs[3]==1:
            out+=blob[regs[4]-4096:regs[4]-4096+regs[5]]
        elif w==0x44000002 and regs[0]==1:
            return out,regs[3]
        elif w!=0x60000000:
            raise ValueError
    raise ValueError

class Pair(unittest.TestCase):
    def setUp(self):
        self.a,self.b=p.build(0),p.build(10)
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d=d.name
    def test_equal(self):
        p.verify(self.a,self.b)
        self.assertEqual([i for i,(a,b) in enumerate(zip(self.a,self.b)) if a!=b],[11])
    def test_header(self):
        for sub,blob in [(0,self.a),(10,self.b)]:
            self.assertEqual(struct.unpack_from(">5I",blob),(0xfeedface,18,sub,2,9))
            self.assertEqual(len(blob),12288)
            self.assertEqual([v for v,r in commands(blob)],[1,1,1,1,2,11,14,12,5])
    def test_segments(self):
        segs=[struct.unpack_from(">16s8I",r,8) for t,r in commands(self.a) if t==1]
        self.assertEqual([r[1] for r in segs],[0,4096,8192,12288])
        self.assertEqual([r[6] for r in segs],[0,5,3,1])
        self.assertEqual([r[3] for r in segs],[0,0,4096,8192])
        self.assertEqual([r[4] for r in segs],[0,4096,4096,4096])
    def test_requests(self):
        for image in (self.a,self.b):
            rows=dict(commands(image))
            self.assertEqual(rows[14][12:].rstrip(b"\0"),b"/usr/lib/dyld")
            self.assertEqual(rows[12][24:].rstrip(b"\0"),b"/usr/lib/libSystem.B.dylib")
    def test_marker(self):
        for image in (self.a,self.b):
            self.assertEqual(simulate(image),(b"S141 marker\n",41))
    def test_rejections(self):
        self.assertRaises(p.Stop,p.build,9)
        for bad in (self.a,self.b[:-1],self.b[:1024]+b"x"+self.b[1025:]):
            self.assertRaises(p.Stop,p.verify,self.a,bad)
    def test_sequence(self):
        calls=[]
        def run(folder,image):
            calls.append(image)
            output,status=simulate(image)
            return status,output,b""
        with contextlib.redirect_stdout(io.StringIO()) as log:
            p.compare(self.d,run)
        self.assertEqual(calls,[self.a,self.b])
        self.assertIn("G4 PAIR COMPLETE",log.getvalue())
        self.assertEqual(os.listdir(self.d),[])
    def test_failure(self):
        for status,output,err in [(0,p.MARK,b""),(41,b"",b""),(-5,b"",b"dyld: incompatible cpu-subtype"),(41,p.MARK,b"warning")]:
            with contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertRaises(p.Stop,p.compare,self.d,lambda *_:(status,output,err))
            self.assertNotIn("COMPLETE",log.getvalue())
            self.assertNotIn("subtype 10 SHA256",log.getvalue())
            self.assertEqual(os.listdir(self.d),[])
    def test_environment_and_cleanup(self):
        with patch.object(p.subprocess,"Popen") as launch:
            child=launch.return_value
            child.poll.return_value=child.returncode=41
            child.communicate.return_value=(p.MARK,b"")
            self.assertEqual(p.run_one(self.d,self.a),(41,p.MARK,b""))
            self.assertEqual(launch.call_args.kwargs["env"],{"LC_ALL":"C","PATH":"/usr/bin:/bin"})
            self.assertEqual(os.listdir(self.d),[])
    def test_collision(self):
        path=Path(self.d)/"marker"
        path.write_bytes(b"old")
        self.assertRaises(OSError,p.run_one,self.d,self.a)
        self.assertEqual(path.read_bytes(),b"old")
    def test_launch_error(self):
        with patch.object(p.subprocess,"Popen",side_effect=OSError()):
            self.assertRaises(OSError,p.run_one,self.d,self.a)
        self.assertEqual(os.listdir(self.d),[])
    def test_timeout(self):
        with patch.object(p.subprocess,"Popen") as proc,patch.object(p.time,"sleep"),patch.object(p.os,"kill") as kill:
            proc.return_value.poll.return_value=None
            self.assertRaises(p.Stop,p.run_one,self.d,self.a)
            kill.assert_called_once_with(proc.return_value.pid,p.signal.SIGKILL)
            self.assertEqual(os.listdir(self.d),[])

if __name__=="__main__":
    unittest.main()
