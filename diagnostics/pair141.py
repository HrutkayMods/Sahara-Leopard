"""Sahara 1.41. Build two original PPC32 marker programs on a Leopard G4.
No compiler, test volume, system image or Apple binary is an input.
"""
import sys
if __name__=="__main__" and sys.path and sys.path[0]==sys.argv[0].rsplit("/",1)[0]:
    del sys.path[0]
import os, struct, hashlib, tempfile, subprocess, time, signal

PAGE=4096
ENTRY=1024
MESSAGE=1088
MARK="S141 marker\n".encode("ascii")
ZERO="\0".encode("ascii")
LOADER="/usr/lib/dyld"
SYSTEM="/usr/lib/libSystem.B.dylib"

class Stop(Exception):
    pass

def need(ok,message):
    if not ok:
        raise Stop(message)

def words(*values):
    return struct.pack(">%dI"%len(values),*values)

def field(name):
    return name.encode("ascii").ljust(16,ZERO)

def segment(name,vm,offset,size,prot,sections):
    return (words(1,56+len(sections))+field(name)+
            words(vm,PAGE,offset,size,prot,prot,len(sections)//68,0)+sections)

def section(name,off,size,flags):
    return field(name)+field("__TEXT")+words(PAGE+off,size,off,2,0,0,flags,0,0)

def request(cmd,name):
    raw=name.encode("ascii")+ZERO
    raw=raw.ljust((len(raw)+3)&~3,ZERO)
    if cmd==14:
        return words(cmd,12+len(raw),12)+raw
    return words(cmd,24+len(raw),24,0,65536,65536)+raw

def marker():
    # Same write and exit sequence as the project's console model.
    # write(1, marker, length), then exit(41). No parameters are read.
    return words(0x38600001,0x38800000+PAGE+MESSAGE,0x38a00000+len(MARK),
                 0x38000004,0x44000002,0x60000000,
                 0x38600029,0x38000001,0x44000002,0x60000000)

def build(sub):
    need(sub in (0,10),"Unexpected subtype.")
    code=marker()
    sections=section("__text",ENTRY,len(code),0x80000400)+section("__const",MESSAGE,len(MARK),0)
    empty=ZERO[:0]
    commands=[segment("__PAGEZERO",0,0,0,0,empty),
              segment("__TEXT",PAGE,0,PAGE,5,sections),
              segment("__DATA",2*PAGE,PAGE,PAGE,3,empty),
              segment("__LINKEDIT",3*PAGE,2*PAGE,PAGE,1,empty),
              words(2,24,2*PAGE,0,2*PAGE,4),
              words(11,80,*([0]*18)),
              request(14,LOADER),request(12,SYSTEM),
              words(5,176,1,40,PAGE+ENTRY,*([0]*39))]
    table=empty.join(commands)
    header=words(0xfeedface,18,sub,2,len(commands),len(table),0x85)
    need(len(header+table)<=ENTRY and ENTRY+len(code)<=MESSAGE,"Image layout error.")
    body=(header+table).ljust(ENTRY,ZERO)+code
    return (body.ljust(MESSAGE,ZERO)+MARK).ljust(3*PAGE,ZERO)

def verify(a,b):
    need(len(a)==len(b)==3*PAGE and a[:8]==b[:8] and a[12:]==b[12:],
         "Pair differs outside the CPU subtype.")
    for sub,image in ((0,a),(10,b)):
        need(image==build(sub),"Unexpected marker program.")
        need(struct.unpack_from(">I",image,8)[0]==sub,"Incorrect subtype.")

def run_one(folder,image):
    path=os.path.join(folder,"marker")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,int("600",8))
    try:
        f=os.fdopen(fd,"wb")
        try:
            f.write(image)
        finally:
            f.close()
        f=open(path,"rb")
        try:
            need(f.read(len(image)+1)==image,"Marker readback mismatch.")
        finally:
            f.close()
        os.chmod(path,int("700",8))
        proc=subprocess.Popen([path],cwd=folder,env={"LC_ALL":"C","PATH":"/usr/bin:/bin"},
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for unused in range(300):
            if proc.poll() is not None:
                break
            time.sleep(0.05)
        if proc.poll() is None:
            os.kill(proc.pid,signal.SIGKILL)
            proc.wait()
            raise Stop("Marker timed out.")
        out,err=proc.communicate()
        return proc.returncode,out,err
    finally:
        os.unlink(path)

def compare(desktop,runner=run_one):
    a,b=build(0),build(10)
    verify(a,b)
    print("S141 source pair verified. Only byte 11 differs (0 versus 10).")
    folder=tempfile.mkdtemp(prefix=".S141-",dir=desktop)
    try:
        for sub,image in ((0,a),(10,b)):
            print("PPC32 subtype %d SHA256 %s"%(sub,hashlib.sha256(image).hexdigest()))
            status,out,err=runner(folder,image)
            kind="none"
            if err:
                kind="other"
                if "incompatible cpu-subtype".encode("ascii") in err:
                    kind="CPU subtype"
            print("Subtype %d marker=%s status=%d diagnostic=%s."%
                  (sub,("no","yes")[int(out==MARK)],status,kind))
            need(out==MARK and status==41 and not err,"Unexpected marker result.")
    finally:
        os.rmdir(folder)
    print("S141 G4 PAIR COMPLETE. G3 comparison pending.")

def main():
    need(len(sys.argv)==1 and os.geteuid()!=0 and sys.platform=="darwin" and
         sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9",
         "Use the Leopard G4 as a normal user.")
    desktop=os.path.realpath(os.path.expanduser("~/Desktop"))
    here=os.path.realpath(os.path.dirname(sys.argv[0]))
    need(here.startswith(desktop+"/") and not desktop.startswith("/Volumes/") and
         os.stat(desktop).st_dev==os.stat(here).st_dev==os.stat("/").st_dev,
         "Use the internal G4 Desktop.")
    compare(desktop)

if __name__=="__main__":
    try:
        main()
    except Stop:
        print("STOP: "+str(sys.exc_info()[1]))
        sys.exit(1)
    except (IOError,OSError):
        print("STOP: G4 local file or launch error, errno %s."%getattr(sys.exc_info()[1],"errno","unknown"))
        sys.exit(1)
