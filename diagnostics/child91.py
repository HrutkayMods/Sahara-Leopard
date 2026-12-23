"""Read one local child's standard output and standard error separately."""
import os
import select
import subprocess
import sys

RESULT = "Host streams verified. 131072 bytes each on stdout and stderr, both orders, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
first = int(sys.argv[1])
try:
    for fd in (first, 3-first):
        tag = "O" if fd == 1 else "E"
        for n in range(32):
            data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
            while data:
                used = os.write(fd, data)
                if used <= 0:
                    sys.exit(5)
                data = data[used:]
        os.close(fd)
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def drain(out, err):
    pending = {out.fileno():"O", err.fileno():"E"}
    if len(pending) != 2:
        raise ValueError("merged streams")
    offsets = {"O":0, "E":0}
    expected = {}
    for tag in offsets:
        expected[tag] = "".join((tag+str(i).zfill(2)+":")*1024 for i in range(32)).encode("ascii")
    while pending:
        ready = select.select(sorted(pending), [], [], 10)[0]
        if not ready:
            raise ValueError("stream timeout")
        for fd in ready:
            if fd not in pending:
                raise ValueError("unexpected stream")
            tag = pending[fd]
            data = os.read(fd, 8191)
            pos = offsets[tag]
            if not data:
                if pos != 131072:
                    raise ValueError("short stream "+tag)
                del pending[fd]
            elif data != expected[tag][pos:pos+len(data)]:
                raise ValueError("wrong stream data "+tag)
            else:
                offsets[tag] += len(data)
    return offsets

def run_case(first, code):
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(first),str(code)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             bufsize=0, close_fds=True)
    try:
        counts = drain(child.stdout, child.stderr)
        if child.wait() != code:
            raise ValueError("wrong stream exit")
        return counts
    finally:
        child.stdout.close()
        child.stderr.close()
        if child.returncode is None:
            child.wait()

def trial():
    for first, code in ((1,0),(2,7)):
        if run_case(first, code) != {"O":131072, "E":131072}:
            raise ValueError("wrong stream size")
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host stream check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
