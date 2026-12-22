"""Read the four source files independently of generated and staged copies."""
import os
import stat
import sys
import baseline
import macho_headers as mh
from prepare_childlifecycle79 import FILES

ROOT = "/Volumes/SorbetG3-Test"
SOURCES = tuple((name, digest) for name, digest in FILES if name.startswith("s36/"))
SOURCES += tuple((name, baseline.HASHES[name]) for name in (baseline.LAUNCHD, baseline.BSM))

def check(root):
    if tuple(name for name, digest in SOURCES) != (
            "s36/launchd-checkpoint", "s36/libbsm.dylib",
            "sbin/launchd.original", "usr/lib/libbsm.dylib"):
        raise ValueError("unexpected source list")
    for name, expected in SOURCES:
        path = os.path.join(root, name)
        if os.path.realpath(path) != path or not stat.S_ISREG(os.lstat(path).st_mode):
            raise ValueError("expected unlinked regular file "+name)
        if mh.sha(mh.read_blob(path)) != expected:
            raise ValueError("source readback mismatch "+name)
    return True

if __name__ == "__main__":
    try:
        check(ROOT)
        print("Verified both s36 inputs and both original system files by SHA-256.")
    except (IOError, OSError, ValueError, mh.Error):
        sys.stderr.write("Source check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
