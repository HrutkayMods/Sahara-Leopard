"""Paired stdout/stderr blocks with an acknowledgement after each pair."""
import os
import select
import subprocess
import sys

RESULT = "Host interleave verified. 32 acknowledged pairs per trial, both starting orders, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
first = int(sys.argv[1])
try:
    for n in range(32):
        for fd in (first, 3-first):
            tag = "O" if fd == 1 else "E"
            data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
            while data:
                used = os.write(fd, data)
                if used <= 0:
                    sys.exit(5)
                data = data[used:]
        if os.read(0, 1) != chr(65+n).encode("ascii"):
            sys.exit(4)
        first = 3-first
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def exchange(child):
    pipes = {child.stdout.fileno():"O", child.stderr.fileno():"E"}
    if len(pipes) != 2:
        raise ValueError("merged streams")
    for number in range(32):
        remaining = {}
        for fd, tag in pipes.items():
            remaining[fd] = ((tag+str(number).zfill(2)+":")*1024).encode("ascii")
        while remaining:
            ready = select.select(sorted(remaining), [], [], 10)[0]
            if not ready:
                raise ValueError("pair timeout")
            for fd in ready:
                if fd not in remaining:
                    raise ValueError("unexpected stream")
                data = os.read(fd, 4096)
                if not data:
                    raise ValueError("early EOF")
                if not remaining[fd].startswith(data):
                    raise ValueError("wrong block "+pipes[fd])
                remaining[fd] = remaining[fd][len(data):]
                if not remaining[fd]:
                    del remaining[fd]
        # Both blocks must be complete before this round is released.
        if os.write(child.stdin.fileno(), chr(65+number).encode("ascii")) != 1:
            raise ValueError("short acknowledgement")
    child.stdin.close()
    pending = set(pipes)
    while pending:
        ready = select.select(sorted(pending), [], [], 10)[0]
        if not ready:
            raise ValueError("EOF timeout")
        for fd in ready:
            if fd not in pending or os.read(fd,1):
                raise ValueError("unexpected trailing output")
            pending.remove(fd)
    return True

def run_case(first, code):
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
        sys.stderr.write("Host interleave check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
