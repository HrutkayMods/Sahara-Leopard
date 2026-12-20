import tempfile, unittest, hashlib, pathlib, contextlib, io
import check_overlays as c
from unittest.mock import patch
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        self.rows=(("test.dylib",hashlib.sha256(b"control").hexdigest(),hashlib.sha256(b"patched").hexdigest()),)
        for mode in ("control","patched"):
            path=self.root/"SaharaCompat07"/mode
            path.mkdir(parents=True)
            (path/"test.dylib").write_bytes(mode.encode())
    def tearDown(self):self.tmp.cleanup()
    def run_check(self):
        with patch.object(c,"ROOT",str(self.root)),patch.object(c,"EXPECTED",self.rows),contextlib.redirect_stdout(io.StringIO()):
            c.check()
    def test_valid(self):self.run_check()
    def test_wrong_hash(self):
        (self.root/"SaharaCompat07/patched/test.dylib").write_bytes(b"bad")
        with self.assertRaises(ValueError):self.run_check()
    def test_missing(self):
        (self.root/"SaharaCompat07/patched/test.dylib").unlink()
        with self.assertRaises(OSError):self.run_check()
    def test_symlink(self):
        p=self.root/"SaharaCompat07/patched/test.dylib";p.unlink()
        p.symlink_to(self.root/"SaharaCompat07/control/test.dylib")
        with self.assertRaises(ValueError):self.run_check()
if __name__=="__main__":unittest.main()
