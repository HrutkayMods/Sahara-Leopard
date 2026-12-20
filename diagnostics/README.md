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

## 0.26-Loop

**Awaiting hardware validation.** This experiment uses the exact 0.25a checkpoint as input. The public source adds [the edit plan](plan_26.py), [the builder](prepare_loop.py) and [the shell checks](checks_26.sh). The 0.25a tools remain available for comparison.

1. Send a 24-byte header with ID `0x5326` to a port created by the diagnostic process.
2. Receive it through the main port set. Check the size, destination port and message ID.
3. Require the next receive on the empty set to time out. Each receive requests 25 ms.
4. Check both worker markers, then stop at the new target.

The new target is **`0x00007acc`**. The old `0x00007ac8` stop does not qualify. A successful exchange would demonstrate this private test path. Service callbacks and job dispatch remain disabled.

| Fault PC | Interpretation |
| --- | --- |
| `0xa1a4` / `0xa1a8` | Buffer or port prerequisite failed |
| `0xa1ac` | Send error |
| `0xa0b4` | Buffer size changed |
| `0xa1e4` / `0xa24c` | Unexpected receive result |
| `0xa21c` | First receive timed out |
| `0xa2b0` | Unexpected second message |
| `0xa2b4` / `0xa2b8` / `0xa2bc` | Size, port or ID mismatch, respectively |
| `0x7ac0` | Worker marker wait expired |

### Offline validation for 0.26

- All 38 tests in the two repository suites passed, including the read-only mount checks.
- A separate PowerPC simulation exercised four successful scenarios and eleven failure cases against both the lab build plan and the public source. The simulation used modeled Mach results.
- The lab archive passed its integrity check. Its edit plan and shell checks match the public files byte for byte. The published builder uses shared helpers and a versioned plan import.

### G4 preparation and installation · Passed

The G4 verified all ten overlay copies, the 0.25a inputs and the mount helpers. Both preparation and verification matched all 68 edits in [the 0.26 plan](plan_26.py) and reported the same checkpoint SHA-256.

`43f44361e3ba78e3857b8307f838227d7eadf433a26ad15fc0552a1dfa8ce478`

The installer confirmed the new diagnostic copies were in place. **The iBook G3 run is pending.** Check the final fault PC and exception subcode against `0x00007acc`, look for raw wait status `0x00000004` and confirm the supervisor finished. The banner alone shows only the target.
