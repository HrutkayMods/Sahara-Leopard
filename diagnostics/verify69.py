#!/usr/bin/env python
"""Read an existing /s69 without relying on local generated output."""
import os, sys, stat
import prepare_stagereadback69 as prep

ROOT = "/Volumes/SorbetG3-Test"
PACKAGE = os.path.dirname(os.path.realpath(__file__))
REFERENCE = "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9"
INSTALLED = (
    ("c.sh","0644","3e634876b8953968ca50387b5ec54a4686b4724cb84af6929bd9d72979a55d07"),
    ("launchd-checkpoint","0755","1779aac76bee5eb58e3e6e0b76c9361586fdb0db0f0c4f6f5ac055d765b9fc6b"),
    ("libbsm.dylib","0755",dict(prep.FILES)["s36/libbsm.dylib"]))

def readback():
    # Independent of generated/ and the installer comparisons.
    stage = os.path.join(ROOT,"s69")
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
            raise ValueError("expected regular file s69/"+name)
        actual = prep.mh.sha(prep.mh.read_blob(path))
        if actual!=expected:
            raise ValueError("readback mismatch s69/"+name)
        actual_mode = "%04o" % stat.S_IMODE(os.lstat(path).st_mode)
        if actual_mode!=mode:
            raise ValueError("s69/"+name+" mode "+actual_mode+" expected "+mode)
        if name!="c.sh" and not os.access(path,os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Readback s69/"+name+" SHA256 "+actual)
        prep.fm.out("Verified s69/"+name+" mode "+mode)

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
    shell = read(pkg, "c_69.sh", "3e634876b8953968ca50387b5ec54a4686b4724cb84af6929bd9d72979a55d07")
    inputs = dict((name,read(root,name,h)) for name,h in prep.FILES)
    prep.prev.load_original(root,prep.prev.LAUNCHD)
    prep.prev.load_original(root,prep.prev.BSM)
    checkpoint = prep.build(inputs["s36/launchd-checkpoint"])
    for name,data in (("launchd-checkpoint",checkpoint),
                      ("libbsm.dylib",inputs["s36/libbsm.dylib"]),("c.sh",shell)):
        if read(root,"s69/"+name) != data:
            raise ValueError("installed file differs "+name)
        if name != "c.sh" and not os.access(os.path.join(root,"s69",name),os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Verified s69/"+name)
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
