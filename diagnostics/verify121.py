#!/usr/bin/env python
"""Read an existing /s121 without relying on local generated output."""
import os, sys, stat
import prepare_childsharedstatus121 as prep

ROOT = "/Volumes/SorbetG3-Test"
PACKAGE = os.path.dirname(os.path.realpath(__file__))
REFERENCE = "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9"
INSTALLED = (
    ("c.sh","0644","62cc9f72c5d479f3fe4ca1a74b8f48af64e7c8fd38e9345ece27c6f88108747e"),
    ("launchd-checkpoint","0755","d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081"),
    ("libbsm.dylib","0755",dict(prep.FILES)["s36/libbsm.dylib"]))

COPY_ORDER = ("launchd-checkpoint", "libbsm.dylib", "c.sh")

def check_copy(name):
    if name not in COPY_ORDER:
        raise ValueError("unexpected copy request")
    stage = os.path.join(ROOT, "s121")
    device = os.stat(ROOT).st_dev
    if os.path.realpath(stage)!=stage:
        raise ValueError("linked s121 path")
    info = os.lstat(stage)
    if (not stat.S_ISDIR(info.st_mode) or info.st_dev!=device or
            stat.S_IMODE(info.st_mode)!=int("755",8)):
        raise ValueError("unexpected s121 directory before copy")
    manifest = dict((n,(mode,digest)) for n,mode,digest in INSTALLED)
    previous = COPY_ORDER[:list(COPY_ORDER).index(name)]
    if sorted(os.listdir(stage))!=sorted(previous):
        raise ValueError("unexpected s121 contents before copying "+name)
    for item in previous:
        path = os.path.join(stage,item)
        info = os.lstat(path)
        mode,digest = manifest[item]
        if (not stat.S_ISREG(info.st_mode) or info.st_dev!=device or
                info.st_nlink!=1 or stat.S_IMODE(info.st_mode)!=int(mode,8) or
                prep.mh.sha(prep.mh.read_blob(path))!=digest):
            raise ValueError("previous copy changed s121/"+item)
    source = os.path.join(PACKAGE,"c_121.sh")
    if name!="c.sh":
        source = os.path.join(PACKAGE,"generated",name)
    if (os.path.realpath(source)!=source or not stat.S_ISREG(os.lstat(source).st_mode)
            or prep.mh.sha(prep.mh.read_blob(source))!=manifest[name][1]):
        raise ValueError("copy source changed "+name)
    if os.path.lexists(os.path.join(stage,name)):
        raise ValueError("copy destination appeared s121/"+name)
    prep.fm.out("Verified source and destination before copying "+name+".")
    return True

def check_layout(empty=False):
    stage = os.path.join(ROOT, "s121")
    if os.path.realpath(stage) != stage:
        raise ValueError("linked s121 path")
    folder = os.lstat(stage)
    device = os.stat(ROOT).st_dev
    if not stat.S_ISDIR(folder.st_mode) or folder.st_dev != device:
        raise ValueError("expected s121 directory on the test volume")
    mode = "%04o" % stat.S_IMODE(folder.st_mode)
    if mode != "0755":
        raise ValueError("s121 directory mode "+mode+" expected 0755")
    names = []
    if not empty:
        for name, mode, digest in INSTALLED:
            info = os.lstat(os.path.join(stage, name))
            if not stat.S_ISREG(info.st_mode) or info.st_dev != device:
                raise ValueError("expected regular file on test volume s121/"+name)
            if info.st_nlink != 1:
                raise ValueError("unexpected hard link count s121/"+name)
            names.append(name)
    if sorted(os.listdir(stage)) != sorted(names):
        raise ValueError("unexpected directory contents in s121. Leave the files in place.")
    if empty:
        prep.fm.out("Verified empty s121 directory, mode 0755, on the test volume.")
    else:
        prep.fm.out("Verified s121 layout. Mode 0755, exactly three regular files, one link each.")
    return True

def readback():
    check_layout()
    # Independent of generated/ and the installer comparisons.
    stage = os.path.join(ROOT,"s121")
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
            raise ValueError("expected regular file s121/"+name)
        actual = prep.mh.sha(prep.mh.read_blob(path))
        if actual!=expected:
            raise ValueError("readback mismatch s121/"+name)
        actual_mode = "%04o" % stat.S_IMODE(os.lstat(path).st_mode)
        if actual_mode!=mode:
            raise ValueError("s121/"+name+" mode "+actual_mode+" expected "+mode)
        if name!="c.sh" and not os.access(path,os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Readback s121/"+name+" SHA256 "+actual)
        prep.fm.out("Verified s121/"+name+" mode "+mode)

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
    shell = read(pkg, "c_121.sh", "62cc9f72c5d479f3fe4ca1a74b8f48af64e7c8fd38e9345ece27c6f88108747e")
    inputs = dict((name,read(root,name,h)) for name,h in prep.FILES)
    prep.prev.load_original(root,prep.prev.LAUNCHD)
    prep.prev.load_original(root,prep.prev.BSM)
    checkpoint = prep.build(inputs["s36/launchd-checkpoint"])
    for name,data in (("launchd-checkpoint",checkpoint),
                      ("libbsm.dylib",inputs["s36/libbsm.dylib"]),("c.sh",shell)):
        if read(root,"s121/"+name) != data:
            raise ValueError("installed file differs "+name)
        if name != "c.sh" and not os.access(os.path.join(root,"s121",name),os.X_OK):
            raise ValueError("missing execute permission "+name)
        prep.fm.out("Verified s121/"+name)
    readback()
    prep.fm.out("Verification complete.")

if __name__ == "__main__":
    try:
        if sys.argv[1:]==["--readback"]:readback()
        elif sys.argv[1:]==["--empty"]:check_layout(True)
        elif len(sys.argv)==3 and sys.argv[1]=="--before-copy":check_copy(sys.argv[2])
        elif len(sys.argv)==1:verify()
        else:raise ValueError("unexpected arguments")
    except (IOError,OSError,ValueError,prep.mh.Error,prep.fm.FormatError):
        prep.fm.out("ERROR: "+str(sys.exc_info()[1]))
        sys.exit(1)
