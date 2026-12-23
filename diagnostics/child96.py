"""Collect both replies when a child closes its input before the parent."""
import errno
import os
import select
import signal
import subprocess
import sys
import child91

RESULT = "Host early input close verified. EPIPE, both replies complete, both orders, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
first = int(sys.argv[1])
try:
    expected = "I00:".encode("ascii") * 1024
    while expected:
        part = os.read(0,len(expected))
        if not part or not expected.startswith(part):
            sys.exit(3)
        expected = expected[len(part):]
    os.close(0)
    if os.write(1, "R".encode("ascii")) != 1:
        sys.exit(4)
    for fd in (first, 3-first):
        tag = "O" if fd == 1 else "E"
        for n in range(32):
            data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
            while data:
                count = os.write(fd,data)
                if count <= 0:
                    sys.exit(5)
                data = data[count:]
        os.close(fd)
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def check_closed(fd):
    # Python normally ignores SIGPIPE. Do not change the caller's settings.
    if signal.getsignal(signal.SIGPIPE) != signal.SIG_IGN:
        raise ValueError("unexpected SIGPIPE setting")
    try:
        os.write(fd,"X".encode("ascii"))
    except OSError:
        if sys.exc_info()[1].errno == errno.EPIPE:
            return True
        raise
    raise ValueError("input still accepted")

def exchange(child):
    fd = child.stdin.fileno()
    out = child.stdout.fileno()
    block = ("I00:"*1024).encode("ascii")
    while block:
        if not select.select([], [fd], [], 10)[1]:
            raise ValueError("input timeout")
        part = block[:512]
        sent = os.write(fd,part)
        if sent <= 0 or sent > len(part):
            raise ValueError("input write failed")
        block = block[sent:]
    if not select.select([out], [], [], 10)[0] or os.read(out,1) != "R".encode("ascii"):
        raise ValueError("missing close acknowledgement")
    check_closed(fd)
    child.stdin.close()
    if child91.drain(child.stdout,child.stderr) != {"O":131072,"E":131072}:
        raise ValueError("wrong reply size")
    return True

def run_case(first,code):
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(first),str(code)],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                             bufsize=0,close_fds=True)
    try:
        exchange(child)
        if child.wait() != code:
            raise ValueError("wrong child exit")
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
        sys.stderr.write("Host early input close check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
