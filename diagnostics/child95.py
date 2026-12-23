"""Exercise simultaneous pipe input and two output streams on the G4."""
import os
import select
import subprocess
import sys

RESULT = "Host duplex verified. Both replies began before input finished, 131072 bytes per pipe, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
first = int(sys.argv[1])
try:
    for n in range(32):
        expected = (("I%02d:" % n) * 1024).encode("ascii")
        while expected:
            part = os.read(0, len(expected))
            if not part or not expected.startswith(part):
                sys.exit(3)
            expected = expected[len(part):]
        for fd in (first, 3-first):
            tag = "O" if fd == 1 else "E"
            data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
            while data:
                count = os.write(fd, data)
                if count <= 0:
                    sys.exit(5)
                data = data[count:]
        first = 3-first
    if os.read(0,1):
        sys.exit(4)
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def exchange(child):
    source = child.stdin.fileno()
    pending = {child.stdout.fileno():"O", child.stderr.fileno():"E"}
    if len(pending) != 2 or source in pending:
        raise ValueError("expected three separate pipes")
    data = {}
    for tag in ("I","O","E"):
        data[tag] = "".join((tag+str(i).zfill(2)+":")*1024 for i in range(32)).encode("ascii")
    pos = {"I":0,"O":0,"E":0}
    total = 131072
    while pending or pos["I"] < total:
        # Hold back the second input block until we have read a full
        # block from each output. Then service all three pipes together.
        limit = total
        if min(pos["O"],pos["E"]) < 4096:
            limit = 4096
        writers = []
        if pos["I"] < limit:
            writers = [source]
        reads, writes, unused = select.select(sorted(pending), writers, [], 10)
        if not reads and not writes:
            raise ValueError("duplex timeout")
        for fd in reads:
            if fd not in pending:
                raise ValueError("unexpected output pipe")
            tag = pending[fd]
            chunk = os.read(fd,8191)
            start = pos[tag]
            if not chunk:
                if start != total:
                    raise ValueError("short reply "+tag)
                del pending[fd]
            elif chunk != data[tag][start:start+len(chunk)]:
                raise ValueError("wrong reply "+tag)
            else:
                pos[tag] += len(chunk)
        if writes:
            if not writers or writes != writers:
                raise ValueError("unexpected input pipe")
            start = pos["I"]
            chunk = data["I"][start:min(start+512,limit)]
            count = os.write(source,chunk)
            if count <= 0 or count > len(chunk):
                raise ValueError("input write failed")
            pos["I"] += count
            if pos["I"] == total:
                child.stdin.close()
    return pos

def run_case(first,code):
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(first),str(code)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             bufsize=0, close_fds=True)
    try:
        if exchange(child) != {"I":131072,"O":131072,"E":131072}:
            raise ValueError("wrong duplex counts")
        if child.wait() != code:
            raise ValueError("wrong duplex exit")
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
        sys.stderr.write("Host duplex check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
