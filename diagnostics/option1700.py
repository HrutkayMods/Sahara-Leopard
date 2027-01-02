"""Offline review of the 17.0.0 front-end-only trial. No disk access."""
from collections import Counter
from sysctl1600 import IMAGES, PREFIX, readonly

FRONT = "/s1700/fsck"
LOADED = (FRONT,) + IMAGES[1:]
DIAGNOSTICS = (FRONT + ": illegal option -- Z", "fsck: ? option?")
HFS_CALLS = tuple(range(0x22304, 0x223b5, 16))
HFS_TARGET = 0x2460c


def helper_vector(options, device):
    """Model the 16.7.5 HFS case using a symbolic device, never a command."""
    if not isinstance(device, str) or not device or "\x00" in device:
        raise ValueError("Missing or malformed device label")
    if not isinstance(options, str) or len(options) > 7 or any(
            c not in "-pdfnyq" for c in options) or (
            options and (options[0] != "-" or "-" in options[1:])):
        raise ValueError("Expected an already formatted option buffer")
    argv = ("fsck_hfs",)
    if len(options) > 1:
        argv += (options,)
    return "/sbin/fsck_hfs", argv + (device, None)


def intermediate_status(raw):
    """Word stored at 0x5140 following a modeled successful waitpid."""
    if type(raw) is not int or not 0 <= raw <= 65535:
        raise ValueError("Expected a 16-bit wait status")
    return 0 if raw & 127 else raw >> 8


def matches_deferred_case(calls, exit_argument):
    """Compare one G4 listing. A match says nothing about the callee's effects."""
    return tuple(calls) == tuple((pc, HFS_TARGET) for pc in HFS_CALLS) and (
        type(exit_argument) is int and exit_argument == 1)


def review(lines, status, before, after):
    """Compare captured child lines excluding display indentation and kernel output."""
    errors = []
    if not readonly(before) or before != after:
        errors.append("mounts")
    if type(status) is not int or status != 8:
        errors.append("status")
    lines = tuple(lines)
    images = [s[len(PREFIX):] for s in lines if s.startswith(PREFIX)]
    if Counter(images) != Counter(LOADED):
        errors.append("images")
    if tuple(s for s in lines if not s.startswith(PREFIX)) != DIAGNOSTICS:
        errors.append("diagnostics")
    return tuple(errors)
