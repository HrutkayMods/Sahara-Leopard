# Diagnostic source

The lab uses a G4 booted from its own disk to prepare copies on a separate FireWire test volume. The iBook then boots that volume with its root mounted read-only. The scripts here cover selected stages of that workflow. They cannot create the initial boot environment.

## File guide

- `faultmap.py` maps PowerPC addresses against on-disk Mach-O images and an early dyld cache. Its default addresses belong to an earlier library investigation.
- `macho_headers.py` and `baseline.py` validate image layout, entry points, imports and inherited stop addresses.
- `check_overlays.py` verifies the ten control and patched library hashes from stage 0.7.
- `plan_25a.py` lists the address, required input word and replacement word for each edit.
- `prepare_private.py` builds an isolated copy and checks that its only difference from the original 0.25 diagnostic is the restored socket instruction.
- `checks_25a.sh` preserves the iBook shell checks for review. Invoking its test function replaces the shell.

## Lab prerequisites

The 0.25a preparation code expects the exact 0.24-Fast-RO checkpoint and companion library, the stage 0.24 mount helper and its library, and matching original copies of `launchd` and `libbsm`. These are specific to the test volume at `/Volumes/SorbetG3-Test`. The runtime also depends on the 0.7 overlays and 0.8 supervisor. None of those binary inputs are distributed here.

The stage scripts were organized for source review by sharing baseline helpers and giving each edit plan a versioned name. Hardware results describe the original lab builds. Offline tests exercise the public source separately. Keep the input checks intact. A hash mismatch means the plan is unsuitable for that file.

## Reading a result

A pass requires the right build, the expected fault PC and exception subcode, raw wait status 4 and a completed supervisor run. An early stop or a different address is useful evidence. Record it before rebooting. The interactive supervisor has no overall timeout.
