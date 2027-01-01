"""Offline checks for Sahara's 16.0.0 supervised CPU query.

Supply the captured child output alone, without shell prompts, indentation
from the display function, or kernel messages. Mount listings and exit
status are separate inputs. Nothing here executes a program or opens a disk.
"""
from collections import Counter
import re

G3_PREFERENCE = (9, 0)
LIBRARY_DIR = "/SaharaCompat07/patched/"
IMAGES = (
    "/s1600/sysctl",
    LIBRARY_DIR + "libgcc_s.1.dylib",
    LIBRARY_DIR + "libSystem.B.dylib",
    LIBRARY_DIR + "libmathCommon.A.dylib",
)
PREFIX = "dyld: loaded: "


def excluded(images):
    """Return paths whose PPC32 subtype is absent from the observed 750 row."""
    return [path for path, subtype in images if subtype not in G3_PREFERENCE]


def subtype_only(stock, reference):
    """Compare two supplied thin PPC32 executable slices, ignoring no code."""
    header = bytes.fromhex("feedface 00000012")
    executable = bytes.fromhex("00000002")
    return (len(stock) >= 28 and stock[:8] == reference[:8] == header
            and stock[8:12] == bytes.fromhex("0000000a")
            and reference[8:12] == bytes(4)
            and stock[12:16] == executable and stock[12:] == reference[12:])


def readonly(listing):
    rows = listing.splitlines()
    if len(rows) != 2:
        return False
    roots = [re.fullmatch(r"(?:root_device|/dev/disk[0-9]+(?:s[0-9]+)*) on / \(([^()]+)\)", row)
             for row in rows]
    roots = [r for r in roots if r]
    if len(roots) != 1 or not set(rows).intersection(
            ("devfs on /dev (devfs, local)", "devfs on /dev (devfs)")):
        return False
    flags = set(roots[0].group(1).split(", "))
    return {"hfs", "read-only"} <= flags and not flags.intersection({"rw", "read-write"})


def review(output, status, before, after):
    """Explain mismatches. An empty tuple means this one query matched."""
    errors = []
    if not readonly(before) or before != after:
        errors.append("mounts")
    if type(status) is not int or status != 0:
        errors.append("status")
    lines = output.splitlines()
    loads = [line[len(PREFIX):] for line in lines if line.startswith(PREFIX)]
    if Counter(loads) != Counter(IMAGES):
        errors.append("images")
    if [line for line in lines if not line.startswith(PREFIX)] != ["18", "9"]:
        errors.append("values")
    return tuple(errors)
