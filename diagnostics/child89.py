"""G4 user test for pending pipe data after reaping and replacing a child."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host buffered exit verified. B reaped before C started, both tails and EOF matched in both orders."

# Keep each tail below 512 bytes. The parent intentionally waits first
# only for these bounded writes to empty pipes. See child88 for bulk data.
CHILD = """
import os, signal, sys
signal.alarm(25)
label, code = sys.argv[1:]
try:
    os.write(1, label.encode("ascii"))
    if os.read(0, 1) != "Q".encode("ascii"):
        sys.exit(3)
    data = "".join("%s%02d=%s\\n" % (label, i, code) for i in range(16)).encode("ascii")
    if os.write(1, data) != len(data):
        sys.exit(4)
except OSError:
    sys.exit(5)
sys.exit(int(code))
"""

def launch(label, status):
    return subprocess.Popen([sys.executable, "-E", "-S", "-c", CHILD, label, str(status)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            close_fds=True, bufsize=0)

def check_tail(child, label, status):
    if child.returncode != status:
        raise ValueError("unconfirmed exit "+label)
    expected = "".join(label + str(i).zfill(2) + "=" + str(status) + "\n"
                       for i in range(16)).encode("ascii")
    offset = 0
    fd = child.stdout.fileno()
    while True:
        if not select.select([fd], [], [], 10)[0]:
            raise ValueError("tail timeout "+label)
        data = os.read(fd, 17)
        if not data:
            if offset != len(expected):
                raise ValueError("short tail "+label)
            return offset
        if data != expected[offset:offset+len(data)]:
            raise ValueError("tail mismatch "+label)
        offset += len(data)

def run_case(reverse):
    children = {}
    codes = {"B":7, "C":0}
    if reverse:
        codes = {"B":0, "C":7}
    try:
        for label in ("B","C"):
            child = launch(label, codes[label])
            children[label] = child
            pair.expect(child, label)
            pair.send(child, "Q")
            child.stdin.close()
            if child.wait() != codes[label]:
                raise ValueError("wrong tail exit "+label)
        # B's read end remains open throughout C's lifetime.
        if children["B"].stdout.fileno() == children["C"].stdout.fileno():
            raise ValueError("shared tail descriptor")
        order = ("B","C")
        if reverse:
            order = ("C","B")
        for label in order:
            if check_tail(children[label], label, codes[label]) != 96:
                raise ValueError("wrong tail size "+label)
    finally:
        for child in children.values():
            if not child.stdin.closed:
                child.stdin.close()
            child.stdout.close()
        for child in children.values():
            if child.returncode is None:
                child.wait()
    return True

def trial():
    run_case(False)
    run_case(True)
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host buffered exit check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
