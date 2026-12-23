"""G4 host test for final output after the parent closes the input pipe."""
import os
import select
import subprocess
import sys
import child91

RESULT = "Host input EOF verified. 131072 bytes in, both replies after close, both orders, exits 0 and 7."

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
    if os.write(1, "R".encode("ascii")) != 1:
        sys.exit(4)
    if os.read(0, 1):
        sys.exit(5)
    for fd in (first, 3-first):
        tag = "O" if fd == 1 else "E"
        for n in range(32):
            data = (("%s%02d:" % (tag, n)) * 1024).encode("ascii")
            while data:
                count = os.write(fd, data)
                if count <= 0:
                    sys.exit(6)
                data = data[count:]
        os.close(fd)
except OSError:
    sys.exit(8)
sys.exit(int(sys.argv[2]))
"""

def send_input(fd):
    data = "".join(("I"+str(i).zfill(2)+":")*1024 for i in range(32)).encode("ascii")
    offset = 0
    while offset < len(data):
        if not select.select([], [fd], [], 10)[1]:
            raise ValueError("input timeout")
        # Keep individual pipe writes small even on older systems.
        chunk = data[offset:offset+512]
        count = os.write(fd, chunk)
        if count <= 0 or count > len(chunk):
            raise ValueError("input write failed")
        offset += count
    return offset

def exchange(child):
    if send_input(child.stdin.fileno()) != 131072:
        raise ValueError("wrong input size")
    out,err = child.stdout.fileno(),child.stderr.fileno()
    if not select.select([out], [], [], 10)[0] or os.read(out,1) != "R".encode("ascii"):
        raise ValueError("missing input acknowledgement")
    if child.poll() is not None or select.select([out,err], [], [], 0)[0]:
        raise ValueError("output or exit before input close")
    child.stdin.close()
    # Reuse the two-channel content and EOF checker from 0.91.
    if child91.drain(child.stdout,child.stderr) != {"O":131072,"E":131072}:
        raise ValueError("wrong reply length")
    return True

def run_case(first,code):
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(first),str(code)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             bufsize=0, close_fds=True)
    try:
        exchange(child)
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
        sys.stderr.write("Host input EOF check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
