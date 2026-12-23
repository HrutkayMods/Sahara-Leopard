"""Read four independent output pipes from two local Python children."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host four pipes verified. 32 rounds, 131072 bytes per pipe, both launch orders, exits 0 and 7."

CHILD = """
import os, signal, sys
signal.alarm(25)
label = sys.argv[1]
first = 1 if label == "B" else 2
try:
    for n in range(32):
        for fd in (first, 3-first):
            tag = "O" if fd == 1 else "E"
            data = (("%s%s%02d" % (label, tag, n)) * 1024).encode("ascii")
            while data:
                count = os.write(fd, data)
                if count <= 0:
                    sys.exit(5)
                data = data[count:]
        if os.read(0, 1) != chr(65+n).encode("ascii"):
            sys.exit(4)
        first = 3-first
except OSError:
    sys.exit(6)
sys.exit(int(sys.argv[2]))
"""

def launch(label,code):
    return subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,label,str(code)],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                            bufsize=0,close_fds=True)

def exchange(children):
    pipes = {}
    if sorted(children) != ["B","C"]:
        raise ValueError("expected B and C")
    for label, child in children.items():
        pipes[child.stdout.fileno()] = label+"O"
        pipes[child.stderr.fileno()] = label+"E"
    if len(pipes) != 4:
        raise ValueError("expected four separate pipes")
    for n in range(32):
        remaining = {}
        for fd,tag in pipes.items():
            remaining[fd] = ((tag+str(n).zfill(2))*1024).encode("ascii")
        while remaining:
            ready = select.select(sorted(remaining), [], [], 10)[0]
            if not ready:
                raise ValueError("four pipe timeout")
            for fd in ready:
                if fd not in remaining:
                    raise ValueError("unexpected descriptor")
                data = os.read(fd,4096)
                if not data:
                    raise ValueError("early EOF "+pipes[fd])
                if not remaining[fd].startswith(data):
                    raise ValueError("wrong block "+pipes[fd])
                remaining[fd] = remaining[fd][len(data):]
                if not remaining[fd]:
                    del remaining[fd]
        # Release the next round only after all four blocks have matched.
        for label in ("B","C"):
            pair.send(children[label],chr(65+n))
    for child in children.values():
        child.stdin.close()
    pending = set(pipes)
    while pending:
        ready = select.select(sorted(pending), [], [], 10)[0]
        if not ready:
            raise ValueError("final EOF timeout")
        for fd in ready:
            if fd not in pending or os.read(fd,1):
                raise ValueError("unexpected trailing data")
            pending.remove(fd)
    return True

def run_case(reverse):
    order = ("B","C")
    if reverse:
        order = ("C","B")
    children = {}
    try:
        children[order[0]] = launch(order[0],7)
        children[order[1]] = launch(order[1],0)
        exchange(children)
        if children[order[0]].wait() != 7 or children[order[1]].wait() != 0:
            raise ValueError("wrong exit status")
    finally:
        for child in children.values():
            for pipe in (child.stdin,child.stdout,child.stderr):
                if not pipe.closed:
                    pipe.close()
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
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host four pipe check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
