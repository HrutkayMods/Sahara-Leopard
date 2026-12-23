"""G4 host test for reading two bounded streams before waiting for exit."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host output drain verified. B and C each delivered 262144 bytes, B=7 and C=0."

CHILD = """
import os, signal, sys
signal.alarm(25)
label = sys.argv[1]
try:
    os.write(1, label.encode("ascii"))
    if os.read(0, 1) != "Q".encode("ascii"):
        sys.exit(4)
    for number in range(64):
        block = (("%s%02d:" % (label, number)) * 1024).encode("ascii")
        while block:
            count = os.write(1, block)
            if count <= 0:
                sys.exit(5)
            block = block[count:]
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def launch(label, status):
    return subprocess.Popen([sys.executable, "-E", "-S", "-c", CHILD, label, str(status)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            close_fds=True, bufsize=0)

def drain(children):
    pending = dict((child.stdout.fileno(), label) for label, child in children.items())
    if len(pending) != 2 or sorted(children) != ["B", "C"]:
        raise ValueError("expected two separate streams")
    expected = {}
    for label in children:
        expected[label] = "".join((label + str(i).zfill(2) + ":") * 1024
                                  for i in range(64)).encode("ascii")
    offsets = {"B": 0, "C": 0}
    while pending:
        ready = select.select(sorted(pending), [], [], 10)[0]
        if not ready:
            raise ValueError("stream timeout")
        if len(set(ready)) != len(ready) or not set(ready).issubset(pending):
            raise ValueError("invalid stream notification")
        # Read at most one chunk per readable pipe in each round.
        for fd in ready:
            label = pending[fd]
            data = os.read(fd, 8191)
            start = offsets[label]
            end = start + len(data)
            if data:
                if data != expected[label][start:end]:
                    raise ValueError("stream mismatch "+label)
                offsets[label] = end
            else:
                if start != 262144:
                    raise ValueError("short stream "+label)
                del pending[fd]
    return offsets

def trial():
    children = {}
    try:
        for label, status in (("B",7),("C",0)):
            children[label] = launch(label, status)
        for label in ("B","C"):
            pair.expect(children[label], label)
        for label in ("B","C"):
            pair.send(children[label], "Q")
            children[label].stdin.close()
        counts = drain(children)
        if counts != {"B":262144, "C":262144}:
            raise ValueError("wrong output lengths")
        statuses = dict((name, child.wait()) for name, child in children.items())
        if statuses != {"B":7, "C":0}:
            raise ValueError("wrong output child status")
    finally:
        # Close read ends before waiting so failed checks cannot leave
        # a child blocked in a write to a full pipe.
        for child in children.values():
            if not child.stdin.closed:
                child.stdin.close()
            child.stdout.close()
        for child in children.values():
            if child.returncode is None:
                child.wait()
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host output drain check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
