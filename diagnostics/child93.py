"""G4 host test for one output reaching EOF while the other remains usable."""
import os
import select
import subprocess
import sys

RESULT = "Host half-close verified. One EOF, live child, reply on the other pipe, both orders, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
first = int(sys.argv[1])
other = 3-first
try:
    os.close(first)
    if os.read(0, 1) != "P".encode("ascii"):
        sys.exit(3)
    tag = "O" if other == 1 else "E"
    for n in range(32):
        data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
        while data:
            used = os.write(other, data)
            if used <= 0:
                sys.exit(5)
            data = data[used:]
    if os.read(0, 1) != "Q".encode("ascii"):
        sys.exit(4)
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def read_ready(fd):
    if not select.select([fd], [], [], 10)[0]:
        raise ValueError("pipe timeout")
    return os.read(fd, 8191)

def release(child, fd, token):
    if child.poll() is not None:
        raise ValueError("early child exit")
    if select.select([fd], [], [], 0)[0]:
        raise ValueError("unexpected output or EOF before "+token)
    if os.write(child.stdin.fileno(), token.encode("ascii")) != 1:
        raise ValueError("short command")

def exchange(child, first):
    streams = {1:child.stdout.fileno(), 2:child.stderr.fileno()}
    closed = streams[first]
    live = streams[3-first]
    if closed == live:
        raise ValueError("merged streams")
    if read_ready(closed):
        raise ValueError("unexpected data on closed pipe")
    # Sending P only after EOF proves the reply was requested afterwards.
    release(child,live,"P")
    tag = {1:"E", 2:"O"}[first]
    expected = "".join((tag+str(i).zfill(2)+":")*1024 for i in range(32)).encode("ascii")
    offset = 0
    while offset < len(expected):
        block = read_ready(live)
        if not block:
            raise ValueError("short reply")
        if block != expected[offset:offset+len(block)]:
            raise ValueError("wrong reply")
        offset += len(block)
    release(child,live,"Q")
    child.stdin.close()
    if read_ready(live):
        raise ValueError("trailing output")
    return offset

def run_case(first, code):
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(first),str(code)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             bufsize=0, close_fds=True)
    try:
        if exchange(child, first) != 131072:
            raise ValueError("wrong length")
        if child.wait() != code:
            raise ValueError("wrong exit status")
    finally:
        if not child.stdin.closed:
            child.stdin.close()
        child.stdout.close()
        child.stderr.close()
        if child.returncode is None:
            child.wait()
    return True

def trial():
    run_case(1,0)
    run_case(2,7)
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host half-close check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
