"""Verify the read-only mount helper and library without executing them."""
import os
import stat
import sys
import macho_headers as mh
from prepare_childlifecycle79 import FILES

ROOT = "/Volumes/SorbetG3-Test"
HELPERS = tuple((name, digest) for name, digest in FILES if name.startswith("SaharaMount24/"))

def check(root):
    if tuple(k for k,h in HELPERS) != ("SaharaMount24/mount","SaharaMount24/libutil.dylib"):
        raise ValueError("missing mount reference")
    for name,expected in HELPERS:
        path = os.path.join(root,name)
        if os.path.realpath(path)!=path or not stat.S_ISREG(os.lstat(path).st_mode):
            raise ValueError("expected regular "+name)
        if mh.sha(mh.read_blob(path))!=expected:
            raise ValueError("readback mismatch "+name)
        if name=="SaharaMount24/mount" and not os.access(path,os.X_OK):
            raise ValueError("mount helper is not executable")
    return True

if __name__=="__main__":
    try:
        check(ROOT)
        print("Verified mount helper and library. Both hashes match and mount is executable.")
    except (IOError,OSError,ValueError,mh.Error):
        sys.stderr.write("Mount check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
