"""Compare the G4 mount table at staging checkpoints. Python 2.5+."""
import os
import re
import sys

ROOT = "/Volumes/SorbetG3-Test"

def device(table, mode, expected=None):
    if mode not in ("install", "verify"):
        raise ValueError("unknown volume check")
    marker = " on " + ROOT + " "
    rows = [line for line in table.splitlines() if marker in line]
    if len(rows) != 1:
        raise ValueError("expected exactly one mount for the test volume")
    name, options = rows[0].split(marker, 1)
    if not re.match(r"^/dev/disk[0-9]+(s[0-9]+)*$", name):
        raise ValueError("unexpected test device")
    if not re.match(r"^\([^()]+\)$", options):
        raise ValueError("unrecognized mount options")
    flags = [item.strip() for item in options[1:-1].split(",")]
    if flags[0] != "hfs" or "local" not in flags:
        raise ValueError("expected a local HFS test volume")
    if mode == "install" and ("read-only" in flags or "ro" in flags):
        raise ValueError("test volume is read-only")
    if expected is not None and name != expected:
        raise ValueError("test device changed during staging")
    return name

if __name__ == "__main__":
    try:
        if len(sys.argv) not in (2, 3):
            raise ValueError("expected mode and optional device")
        if not os.path.isdir(ROOT) or os.path.realpath(ROOT) != ROOT:
            raise ValueError("expected an unlinked test volume root")
        name = device(sys.stdin.read(), *sys.argv[1:])
        sys.stderr.write("Verified local HFS test volume on "+name+".\n")
        sys.stdout.write(name+"\n")
    except (IOError, OSError, ValueError):
        sys.stderr.write("Volume check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
