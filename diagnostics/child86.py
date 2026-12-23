"""G4 host check for an output pipe closing before its child exits."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host early EOF verified. Children alive at EOF, released to exit 0 and 7."

# The parent only sends the requested exit status after observing EOF.
CHILD = """
import os, signal, sys
signal.alarm(25)
os.write(1, "R".encode("ascii"))
if os.read(0, 1) != "C".encode("ascii"):
    sys.exit(3)
os.close(1)
release = os.read(0, 1)
if release == "0".encode("ascii"):
    sys.exit(0)
if release == "7".encode("ascii"):
    sys.exit(7)
sys.exit(4)
"""

def start():
    return subprocess.Popen([sys.executable, "-E", "-S", "-c", CHILD],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            close_fds=True, bufsize=0)

def check_eof(child):
    if not select.select([child.stdout], [], [], 10)[0]:
        raise ValueError("output closure timeout")
    if os.read(child.stdout.fileno(), 1):
        raise ValueError("extra data before EOF")
    if child.poll() is not None:
        raise ValueError("child exited before release")

def run_case(status):
    if status not in (0, 7):
        raise ValueError("unknown exit case")
    child = start()
    try:
        pair.expect(child, "R")
        pair.send(child, "C")
        check_eof(child)
        pair.send(child, str(status))
        child.stdin.close()
        if child.wait() != status:
            raise ValueError("wrong status after EOF")
    finally:
        if not child.stdin.closed:
            child.stdin.close()
        if child.returncode is None:
            child.wait()
        child.stdout.close()
    return True

def trial():
    run_case(0)
    run_case(7)
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host early EOF check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
