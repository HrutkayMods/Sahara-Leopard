"""G4 user test of independent child lifetimes. Python 2.5 compatible."""
import os
import select
import subprocess
import sys

CHILD = """
import os, signal, sys
signal.alarm(25)
label = sys.argv[1]
os.write(1, label.encode("ascii"))
if label == "A":
    if os.read(0, 1) != "P".encode("ascii"):
        sys.exit(3)
    os.write(1, "Y".encode("ascii"))
if os.read(0, 1) != "Q".encode("ascii"):
    sys.exit(4)
sys.exit(int(sys.argv[2]))
"""
RESULT = "Host pair A and B ready. Reaped B=7, A answered, reaped A=0."

def start(label, status):
    return subprocess.Popen([sys.executable, "-E", "-S", "-c", CHILD, label, str(status)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            close_fds=True, bufsize=0)

def expect(child, token):
    if not select.select([child.stdout], [], [], 10)[0]:
        raise ValueError("reply timeout")
    if os.read(child.stdout.fileno(), 1) != token.encode("ascii"):
        raise ValueError("missing or wrong child reply")
    if child.poll() is not None:
        raise ValueError("early exit")

def send(child, token):
    if os.write(child.stdin.fileno(), token.encode("ascii")) != 1:
        raise ValueError("short command")

def finish(child, status):
    send(child, "Q")
    child.stdin.close()
    if child.wait() != status:
        raise ValueError("unexpected exit status")
    if os.read(child.stdout.fileno(), 1):
        raise ValueError("extra child output")

def trial():
    children = []
    try:
        a = start("A", 0)
        children.append(a)
        b = start("B", 7)
        children.append(b)
        expect(a, "A")
        expect(b, "B")
        finish(b, 7)
        send(a, "P")
        expect(a, "Y")
        finish(a, 0)
    finally:
        for child in children:
            if not child.stdin.closed:
                child.stdin.close()
        for child in children:
            child.wait()
            child.stdout.close()
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host pair check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
