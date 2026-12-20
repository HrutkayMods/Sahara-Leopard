#!/usr/bin/env python
# Read-only verification using the successful 0.7 preparation report.
# Compatible with Python 2.5. No Apple binaries supplied.
import os, sys, hashlib, stat
ROOT="/Volumes/SorbetG3-Test"
EXPECTED = (
    ('libncurses.5.4.dylib',
     'f057f7f0bba45a07d953eebefee57e699f8772e01edc4884df7fede306bb4262',
     '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
    ('libiconv.2.dylib',
     'e985722d6eb14f4c8af3f466230bf307ac24b10db53d1a8e9d6f1d167546f3f0',
     '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
    ('libSystem.B.dylib',
     'fb6ace8c3e44e5219b0f25be6744f2d5049a87922d4044253785f77fc984e495',
     'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('libgcc_s.1.dylib',
     '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb',
     '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('libmathCommon.A.dylib',
     '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798',
     '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
)
def check():
    root=os.path.realpath(ROOT)
    if root!=ROOT or not os.path.isdir(root):raise ValueError("missing exact external root")
    parent=os.path.join(root,"SaharaCompat07")
    if os.path.islink(parent) or not os.path.isdir(parent):raise ValueError("missing overlay directory")
    for variant,idx in (("control",1),("patched",2)):
        folder=os.path.join(parent,variant)
        if os.path.islink(folder) or not os.path.isdir(folder):raise ValueError("missing overlay: "+variant)
        for row in EXPECTED:
            path=os.path.join(folder,row[0])
            if os.path.islink(path) or not stat.S_ISREG(os.stat(path).st_mode):
                raise ValueError("not a regular overlay file: "+path)
            if os.path.getsize(path)>64*1024*1024:raise ValueError("oversized overlay file: "+path)
            f=open(path,"rb")
            try:
                h=hashlib.sha256()
                while True:
                    data=f.read(65536)
                    if not data:break
                    h.update(data)
            finally:f.close()
            if h.hexdigest()!=row[idx]:raise ValueError("hash mismatch: "+path)
            sys.stdout.write("Verified "+variant+"/"+row[0]+"\n")
    sys.stdout.write("All ten 0.7 overlay copies match the successful preparation report.\n")
if __name__=="__main__":
    try:check()
    except (IOError,OSError,ValueError):
        sys.stderr.write("ERROR: "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
