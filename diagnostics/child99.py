"""G4 host test for replacing one of two children between four-pipe rounds."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host handoff verified. 16 rounds, one replacement, 16 more rounds, both survivor orders."

CHILD = """
import os, signal, sys
signal.alarm(25)
label = sys.argv[1]
start, stop, code = [int(v) for v in sys.argv[2:]]
try:
    os.write(1,label.encode("ascii"))
    if os.read(0,1) != "G".encode("ascii"):
        sys.exit(3)
    for n in range(start,stop):
        order = (1,2) if (n + ord(label)) % 2 else (2,1)
        for fd in order:
            tag = "O" if fd == 1 else "E"
            data = (("%s%s%02d" % (label, tag, n))*1024).encode("ascii")
            while data:
                count = os.write(fd,data)
                if count <= 0:
                    sys.exit(5)
                data = data[count:]
        if os.read(0,1) != chr(65+n).encode("ascii"):
            sys.exit(4)
except OSError:
    sys.exit(6)
sys.exit(code)
"""

def launch(label,start,stop,code):
    return subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,label,
                             str(start),str(stop),str(code)],stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                            bufsize=0,close_fds=True)

def read_round(active,n):
    remaining = {}
    for label,child in active.items():
        for stream,tag in ((child.stdout,"O"),(child.stderr,"E")):
            remaining[stream.fileno()] = ((label+tag+str(n).zfill(2))*1024).encode("ascii")
    if len(remaining) != 4 or len(active) != 2:
        raise ValueError("expected four independent pipes")
    while remaining:
        ready = select.select(sorted(remaining),[],[],10)[0]
        if not ready:
            raise ValueError("round timeout")
        for fd in ready:
            if fd not in remaining:
                raise ValueError("unexpected pipe")
            data = os.read(fd,4096)
            if not data or not remaining[fd].startswith(data):
                raise ValueError("missing or wrong block in round "+str(n+1))
            remaining[fd] = remaining[fd][len(data):]
            if not remaining[fd]:
                del remaining[fd]

def collect(child,code):
    child.stdin.close()
    for pipe in (child.stdout,child.stderr):
        if not select.select([pipe],[],[],10)[0] or os.read(pipe.fileno(),1):
            raise ValueError("missing EOF or extra data")
        pipe.close()
    if child.wait() != code:
        raise ValueError("wrong exit code")

def check_survivor(child):
    if child.poll() is not None or select.select([child.stdout,child.stderr],[],[],0)[0]:
        raise ValueError("survivor exited or advanced early")

def run_case(keep,retire):
    active = {}
    try:
        for label in ("B","C"):
            if label == keep:
                active[label] = launch(label,0,32,0)
            else:
                active[label] = launch(label,0,16,7)
            pair.expect(active[label],label)
        for label in ("B","C"):
            pair.send(active[label],"G")
        for n in range(32):
            read_round(active,n)
            if n == 15:
                # Withhold the survivor's acknowledgement until D is ready.
                pair.send(active[retire],chr(65+n))
                collect(active[retire],7)
                del active[retire]
                check_survivor(active[keep])
                active["D"] = launch("D",16,32,0)
                pair.expect(active["D"],"D")
                check_survivor(active[keep])
                pair.send(active["D"],"G")
                pair.send(active[keep],chr(65+n))
            else:
                for label in sorted(active):
                    pair.send(active[label],chr(65+n))
        collect(active["D"],0)
        collect(active[keep],0)
    finally:
        for child in active.values():
            for pipe in (child.stdin,child.stdout,child.stderr):
                if not pipe.closed:
                    pipe.close()
        for child in active.values():
            if child.returncode is None:
                child.wait()
    return True

def trial():
    run_case("B","C")
    run_case("C","B")
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host handoff check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
