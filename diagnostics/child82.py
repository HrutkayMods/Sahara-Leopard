"""One G4 child replacement in a local Python parent. No service registration."""
import sys
import select
import child81 as pair

RESULT = "Host replacement B=7, C ready, A answered, C=0, A=0."

def trial():
    children = []
    def launch(label, status):
        child = pair.start(label, status)
        children.append(child)
        return child
    try:
        a = launch("A", 0)
        b = launch("B", 7)
        pair.expect(a, "A")
        pair.expect(b, "B")
        # The expected status and empty output pipe are prerequisites.
        # There is one replacement and no automatic retry loop.
        pair.finish(b, 7)
        c = launch("C", 0)
        pair.expect(c, "C")
        pair.send(a, "P")
        pair.expect(a, "Y")
        if c.poll() is not None:
            raise ValueError("replacement exited before release")
        pair.finish(c, 0)
        pair.finish(a, 0)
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
        sys.stderr.write("Host replacement check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
