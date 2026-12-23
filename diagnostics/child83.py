"""Exercise a one-replacement limit with short-lived G4 test children."""
import os
import select
import sys
import child81 as pair

RESULT = "Host limit verified. 0 stopped, 7 then 0 recovered, 7 then 7 stopped at limit."

def collect(label, requested):
    child = pair.start(label, requested)
    try:
        pair.expect(child, label)
        pair.send(child, "Q")
        child.stdin.close()
        status = child.wait()
        if os.read(child.stdout.fileno(), 1):
            raise ValueError("extra child output")
        if status not in (0, 7):
            raise ValueError("unexpected child status")
        return status
    finally:
        if not child.stdin.closed:
            child.stdin.close()
        child.wait()
        child.stdout.close()

def run_case(first, second):
    # The observed result decides whether a second child is needed.
    if first not in (0, 7) or second not in (0, 7):
        raise ValueError("unknown test input")
    status = collect("B", first)
    if status == 0:
        return (status,)
    return (status, collect("C", second))

def trial():
    for first, second, expected in ((0, 7, (0,)), (7, 0, (7, 0)), (7, 7, (7, 7))):
        if run_case(first, second) != expected:
            raise ValueError("wrong exit sequence")
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host limit check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
