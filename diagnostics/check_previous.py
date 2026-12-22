#!/usr/bin/env python
"""Read-only comparison of optional earlier launch scripts on the G4."""
import os, stat, hashlib

ROOT = "/Volumes/SorbetG3-Test"
EXPECTED = (
    ("s45", "efdd5efdc92c82dcf31df141b060144f3f3a1aa6c370e0b0425a26578a65cf04"),
    ("s46", "26bcc845d13e15ec18151f5aeb459347ae7a8788fb958afe82da2fab8da9a7dd"),
    ("s47", "3e50206a5d0b101008bd8b16118716cc79ca292e2e5354e3f5324bdde46a5684"),
)

def report():
    for stage, expected in EXPECTED:
        name = stage + "/c.sh"
        path = os.path.join(ROOT, name)
        try:
            if os.path.realpath(path) != path:
                print("Earlier " + name + " skipped (linked path)")
                continue
            info = os.lstat(path)
            mode = stat.S_IMODE(info.st_mode)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
                print("Earlier " + name + " skipped (unexpected file)")
                continue
            handle = open(path,"rb")
            try:
                digest = hashlib.sha256(handle.read(16385)).hexdigest()
            finally:
                handle.close()
            result = "matches package" if digest == expected else "DIFFERS from package"
            print("Earlier %s mode %04o, content %s" % (name,mode,result))
        except (IOError,OSError):
            print("Earlier " + name + " unavailable")

if __name__ == "__main__":
    report()
