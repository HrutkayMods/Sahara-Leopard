"""Observe pipe closure and verify the corresponding G4 child exit."""
import os
import select
import sys
import child81 as pair

RESULT = "Host exit order verified. B=7 then C=0, C=0 then B=7."

def observe(pending):
    # A readable pipe can contain data or EOF. Only EOF is expected
    # after the readiness labels have been consumed.
    pipes = dict((child.stdout.fileno(), label) for label, child in pending.items())
    ready = select.select(sorted(pipes), [], [], 10)[0]
    if not ready:
        raise ValueError("exit pipe timeout")
    if len(ready) != 1 or ready[0] not in pipes:
        raise ValueError("ambiguous exit notification")
    fd = ready[0]
    if os.read(fd, 1):
        raise ValueError("unexpected child output before EOF")
    label = pipes[fd]
    # EOF by itself does not prove exit. Collect the actual status.
    return (label, pending[label].wait())

def run_case(first):
    if first not in ("B", "C"):
        raise ValueError("unknown child")
    children = {}
    pending = {}
    observed = []
    try:
        for label, code in (("B", 7), ("C", 0)):
            child = pair.start(label, code)
            children[label] = child
            pending[label] = child
        for label in ("B", "C"):
            pair.expect(children[label], label)
        order = ("B", "C")
        if first == "C":
            order = ("C", "B")
        for release in order:
            child = pending[release]
            pair.send(child, "Q")
            child.stdin.close()
            label, status = observe(pending)
            if label != release:
                raise ValueError("unexpected child finished first")
            observed.append((label, status))
            del pending[label]
            for other in pending.values():
                if other.poll() is not None:
                    raise ValueError("sibling exited before release")
        return tuple(observed)
    finally:
        for child in children.values():
            if not child.stdin.closed:
                child.stdin.close()
        for child in children.values():
            child.wait()
            child.stdout.close()

def trial():
    if run_case("B") != (("B", 7), ("C", 0)):
        raise ValueError("B-first exit mismatch")
    if run_case("C") != (("C", 0), ("B", 7)):
        raise ValueError("C-first exit mismatch")
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host exit order check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
