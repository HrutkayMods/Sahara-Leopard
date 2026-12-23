"""Verify a sibling's reply between a broken input pipe and output collection."""
import os
import select
import subprocess
import sys
import child81 as pair
import child96 as early
import child91 as streams

RESULT = "Host sibling verified. B input closed, A answered before B drain, both exits matched in both trials."

def close_input(b):
    fd = b.stdin.fileno()
    data = ("I00:"*1024).encode("ascii")
    while data:
        if not select.select([], [fd], [], 10)[1]:
            raise ValueError("B input timeout")
        part = data[:512]
        sent = os.write(fd,part)
        if sent <= 0 or sent > len(part):
            raise ValueError("short B input")
        data = data[sent:]
    if not select.select([b.stdout], [], [], 10)[0]:
        raise ValueError("B acknowledgement timeout")
    if os.read(b.stdout.fileno(),1) != "R".encode("ascii"):
        raise ValueError("wrong B acknowledgement")
    early.check_closed(fd)
    b.stdin.close()

def run_case(first, a_code, b_code):
    a = pair.start("A",a_code)
    b = None
    try:
        pair.expect(a,"A")
        b = subprocess.Popen([sys.executable,"-E","-S","-c",early.CHILD,str(first),str(b_code)],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                             bufsize=0,close_fds=True)
        close_input(b)
        # B's bulk outputs remain unread until a fresh response from A.
        if a.poll() is not None or select.select([a.stdout], [], [], 0)[0]:
            raise ValueError("unexpected sibling output or exit")
        pair.send(a,"P")
        pair.expect(a,"Y")
        if streams.drain(b.stdout,b.stderr) != {"O":131072,"E":131072}:
            raise ValueError("wrong B lengths")
        if b.wait() != b_code:
            raise ValueError("wrong B exit")
        pair.finish(a,a_code)
    finally:
        # Close all pipes before waiting, even when B is blocked in write.
        for child in (a,b):
            if child is not None:
                for pipe in (child.stdin,child.stdout,child.stderr):
                    if pipe is not None and not pipe.closed:
                        pipe.close()
        for child in (a,b):
            if child is not None and child.returncode is None:
                child.wait()
    return True

def trial():
    run_case(1,0,7)
    run_case(2,7,0)
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host sibling check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
