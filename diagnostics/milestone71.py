"""Read-only verification of the 0.70 G3 reference on the G4 test disk."""
import os
import stat
import sys
import macho_headers as mh

ROOT = "/Volumes/SorbetG3-Test"
REFERENCE70 = (
    ("c.sh", "0644", "c3aa3b7b7f7b561c58c8838b247235b00e0f3ea074812fcd63e2975d7ee40eac"),
    ("launchd-checkpoint", "0755", "d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081"),
    ("libbsm.dylib", "0755", "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c"))

def check(root):
    folder = os.path.join(root, "s70")
    if os.path.realpath(folder) != folder or not os.path.isdir(folder):
        raise ValueError("expected original s70 directory")
    for name, mode, digest in REFERENCE70:
        path = os.path.join(folder, name)
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or os.path.realpath(path) != path:
            raise ValueError("expected regular s70/"+name)
        if "%04o" % stat.S_IMODE(info.st_mode) != mode:
            raise ValueError("mode mismatch s70/"+name)
        if mh.sha(mh.read_blob(path)) != digest:
            raise ValueError("content mismatch s70/"+name)
    return True

if __name__ == "__main__":
    try:
        check(ROOT)
        print("Verified s70 reference. All three hashes and modes match.")
    except (IOError, OSError, ValueError, mh.Error):
        sys.stderr.write("Reference check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
