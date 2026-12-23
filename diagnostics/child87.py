"""Test one child exiting while a second still owns the shared output pipe."""
import os
import select
import subprocess
import sys
import child81 as pair

RESULT = "Host late EOF verified. B reaped, A replied, shared EOF after A in both trials."

def launch(writer, label, code):
    return subprocess.Popen([sys.executable, "-E", "-S", "-c", pair.CHILD, label, str(code)],
                            stdin=subprocess.PIPE, stdout=writer,
                            close_fds=True, bufsize=0)

def expect(reader, token):
    if not select.select([reader], [], [], 10)[0]:
        raise ValueError("shared pipe timeout")
    if os.read(reader, 1) != token.encode("ascii"):
        raise ValueError("unexpected shared pipe data or EOF")

def release(child):
    pair.send(child, "Q")
    child.stdin.close()
    return child.wait()

def run_case(order, b_code, a_code):
    if order not in (("A","B"), ("B","A")) or (b_code,a_code) not in ((7,0),(0,7)):
        raise ValueError("unknown shared pipe case")
    codes = {"A": a_code, "B": b_code}
    children = {}
    reader, writer = os.pipe()
    try:
        for label in order:
            children[label] = launch(writer, label, codes[label])
            expect(reader, label)
        # Only the two children should now have the write end.
        os.close(writer)
        writer = None
        a, b = children["A"], children["B"]
        if a.poll() is not None or b.poll() is not None:
            raise ValueError("early child exit")
        # Waiting for EOF here would stall because A still owns the pipe.
        if release(b) != b_code:
            raise ValueError("wrong B status")
        if a.poll() is not None or select.select([reader], [], [], 0)[0]:
            raise ValueError("expected a live sibling and a quiet pipe")
        pair.send(a, "P")
        expect(reader, "Y")
        if a.poll() is not None:
            raise ValueError("A exited before release")
        if release(a) != a_code:
            raise ValueError("wrong A status")
        expect(reader, "")
    finally:
        if writer is not None:
            os.close(writer)
        for child in children.values():
            if not child.stdin.closed:
                child.stdin.close()
        for child in children.values():
            if child.returncode is None:
                child.wait()
        os.close(reader)
    return True

def trial():
    run_case(("A","B"), 7, 0)
    run_case(("B","A"), 0, 7)
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host late EOF check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
