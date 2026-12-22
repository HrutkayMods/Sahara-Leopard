#!/usr/bin/env python
"""Read an existing /s70 without relying on local generated output."""
import os, sys, stat
import prepare_queueisolation70 as prep

ROOT = "/Volumes/SorbetG3-Test"
PACKAGE = os.path.dirname(os.path.realpath(__file__))
REFERENCE = "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9"
INSTALLED = (
    ("c.sh","0644","c3aa3b7b7f7b561c58c8838b247235b00e0f3ea074812fcd63e2975d7ee40eac"),
    ("launchd-checkpoint","0755","d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081"),
    ("libbsm.dylib","0755",dict(prep.FILES)["s36/libbsm.dylib"]))

def readback():
    # Independent of generated/ and the installer comparisons.
    stage = os.path.join(ROOT,"s70")
    for folder in (ROOT,stage,os.path.join(ROOT,"sbin")):
        if os.path.realpath(folder)!=folder or not os.path.isdir(folder):
            raise ValueError("expected unlinked directory "+folder)
    for path in (os.path.join(ROOT,"sbin","launchd"),os.path.join(PACKAGE,"expected-08-shell")):
        if os.path.realpath(path)!=path or not stat.S_ISREG(os.lstat(path).st_mode):
            raise ValueError("expected regular supervisor or reference")
    if prep.mh.sha(prep.mh.read_blob(os.path.join(PACKAGE,"expected-08-shell")))!=REFERENCE:
        raise ValueError("supervisor reference differs")
    for name,mode,expected in INSTALLED:
        path = os.path.join(stage,name)
        if os.path.realpath(path)!=path or not stat.S_ISREG(os.lstat(path).st_mode):
            raise ValueError("expected regular file s70/"+name)
        actual = prep.mh.sha(prep.mh.read_blob(path))
        if actual!=expected:
            raise ValueError("readback mismatch s70/"+name)
        actual_mode = "%04o" % stat.S_IMODE(os.lstat(path).st_mode)
        if actual_mode!=mode:
            raise ValueError("s70/"+name+" mode "+actual_mode+" expected "+mode)
        if name!="c.sh" and not os.access(path,os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Readback s70/"+name+" SHA256 "+actual)
        prep.fm.out("Verified s70/"+name+" mode "+mode)

def verify():
    root = "/Volumes/SorbetG3-Test"
    if os.path.realpath(root) != root or not os.path.isdir(root):
        raise ValueError("expected external test volume")
    pkg = os.path.dirname(os.path.realpath(__file__))
    def read(folder, name, digest=None):
        path = os.path.join(folder, name)
        if os.path.realpath(path) != path or not stat.S_ISREG(os.lstat(path).st_mode):
            raise ValueError("expected regular file "+name)
        data = prep.mh.read_blob(path)
        if digest and prep.mh.sha(data) != digest:
            raise ValueError("hash mismatch "+name)
        return data
    read(pkg, "expected-08-shell", "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9")
    shell = read(pkg, "c_70.sh", "c3aa3b7b7f7b561c58c8838b247235b00e0f3ea074812fcd63e2975d7ee40eac")
    inputs = dict((name,read(root,name,h)) for name,h in prep.FILES)
    prep.prev.load_original(root,prep.prev.LAUNCHD)
    prep.prev.load_original(root,prep.prev.BSM)
    checkpoint = prep.build(inputs["s36/launchd-checkpoint"])
    for name,data in (("launchd-checkpoint",checkpoint),
                      ("libbsm.dylib",inputs["s36/libbsm.dylib"]),("c.sh",shell)):
        if read(root,"s70/"+name) != data:
            raise ValueError("installed file differs "+name)
        if name != "c.sh" and not os.access(os.path.join(root,"s70",name),os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Verified s70/"+name)
    readback()
    prep.fm.out("Verification complete.")

if __name__ == "__main__":
    try:
        if sys.argv[1:]==["--readback"]:readback()
        elif len(sys.argv)==1:verify()
        else:raise ValueError("unexpected arguments")
    except (IOError,OSError,ValueError,prep.mh.Error,prep.fm.FormatError):
        prep.fm.out("ERROR: "+str(sys.exc_info()[1]))
        sys.exit(1)
