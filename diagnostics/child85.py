"""G4 host test for two pending pipe closures. Python 2.5 compatible."""
import os
import select
import sys
import child81 as pair

RESULT = "Host exit batch verified. Both pipes ready together, B=7 and C=0 in both trials."

def collect(children):
    pipes = dict((child.stdout.fileno(), label) for label, child in children.items())
    if len(pipes) != 2 or sorted(children) != ["B", "C"]:
        raise ValueError("expected two distinct child pipes")
    # Keep each pipe unread until both have signaled. This avoids making
    # the result depend on the relative scheduling of the two children.
    pending = set(pipes)
    while pending:
        ready = select.select(sorted(pending), [], [], 10)[0]
        if not ready:
            raise ValueError("batch readiness timeout")
        if len(set(ready)) != len(ready) or not set(ready).issubset(pending):
            raise ValueError("incorrect pending pipe set")
        pending.difference_update(ready)
    ready = select.select(sorted(pipes), [], [], 0)[0]
    if sorted(ready) != sorted(pipes):
        raise ValueError("incomplete exit batch")
    for fd in ready:
        if os.read(fd, 1):
            raise ValueError("unexpected child output before EOF")
    # EOF is a notification. Use wait() for the actual exit status.
    statuses = {}
    for fd in ready:
        label = pipes[fd]
        statuses[label] = children[label].wait()
    if statuses != {"B": 7, "C": 0}:
        raise ValueError("wrong batch exit status")
    return statuses

def run_case(order):
    if order not in (("B","C"), ("C","B")):
        raise ValueError("unknown child order")
    children = {}
    codes = {"B": 7, "C": 0}
    try:
        for label in order:
            children[label] = pair.start(label, codes[label])
        for label in order:
            pair.expect(children[label], label)
        for label in order:
            pair.send(children[label], "Q")
            children[label].stdin.close()
        return collect(children)
    finally:
        for child in children.values():
            if not child.stdin.closed:
                child.stdin.close()
        for child in children.values():
            if child.returncode is None:
                child.wait()
            child.stdout.close()

def trial():
    run_case(("B","C"))
    run_case(("C","B"))
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT + "\n")
    except (IOError, OSError, ValueError, select.error):
        sys.stderr.write("Host exit batch check stopped. " + str(sys.exc_info()[1]) + "\n")
        sys.exit(1)
