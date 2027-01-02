"""Offline comparisons for the supervised 18.0.0 no-device diagnostic.

Inputs are supplied by the caller. No checker or disk access is needed.
"""
from collections import Counter
from sysctl1600 import IMAGES, PREFIX, readonly

HELPER = "/s1800/fsck_hfs"
LOADS = tuple(PREFIX + path for path in (HELPER,) + IMAGES[1:])
REJECT = HELPER + ": illegal option -- Z"
SITES = tuple(range(0x22304, 0x223b5, 16))


def usage_calls(calls, exit_argument):
    """Compare the G4 usage graph after the twelve private output edits."""
    return (type(exit_argument) is int and exit_argument == 1 and
            tuple(calls) == tuple((pc, 0x260f4) for pc in SITES))


def deferred_open(errno, success_at=0):
    """Model the original deferred loop only, assuming the root child reached it.

    Return (opens, one-second sleep requests, reaches buffered write).
    Zero means no successful open. No elapsed time or write is observed.
    """
    if type(errno) is not int or errno <= 0:
        raise ValueError("Expected a positive failure number")
    if type(success_at) is not int or success_at < 0:
        raise ValueError("Expected zero or a one-based attempt")
    for attempt in range(1, 61):
        if attempt == success_at:
            return attempt, attempt - 1, True
        if errno != 30:
            return attempt, 0, False
    return 60, 60, False


def review(lines, expected, status, before, after):
    """Compare child lines, without kernel notices or display indentation.

    Supply the twelve independently expected usage lines for the test image.
    """
    lines, expected = tuple(lines), tuple(expected)
    errors = []
    if Counter(lines[:4]) != Counter(LOADS):
        errors.append("images")
    if lines[4:5] != (REJECT,):
        errors.append("rejection")
    if len(expected) != 12 or lines[5:] != expected:
        errors.append("usage")
    if type(status) is not int or status != 1:
        errors.append("status")
    if before != after or not readonly(before):
        errors.append("mounts")
    return tuple(errors)
