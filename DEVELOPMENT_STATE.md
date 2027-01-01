# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **6.5.0 DirectHold passed 14/14 on the 800 MHz iBook G3.** See the [hardware log](CHANGELOG.md#650-directhold) for this result and 6.2.5.
- Private package `Sahara-Leopard-6.5.0-DirectHold.zip` SHA-256 `3792e078f11b26c8d6129a31bb27ffbfa042f4d1a42aed5e3007391f54d7f7f7`. Recover this exact ZIP or the newer private checkpoint before changing the installer. The full package passed 177 offline tests. The [public parent routines](diagnostics/hold650.py) have 15 offline instruction tests.
- Stage with `bash stage650.sh` on the G4. The confirmed G3 commands were `source /s650/c.sh` then `s650 c`. The fixed-child parent returned 60. The keyboard parent returned 65 after three sleeps, a PID match and exit 46. The mounts stayed read-only and the prompt returned on the same screen. Preserve the G4 recovery folder, supervisor and earlier stages. No startup trial is armed.
- Next private target is 6.7.5. Test the branch from `0x80b4` directly to `0x811c` with a bounded loop. Loading the sleep argument replaces the wait return register. Keep the exit-status check and distinguish it from 6.5.0's saved wait PID check. The next scheduled GitHub update follows hardware confirmation of 7.0.0.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- 5.0.0 startup reached the single-user Bash keyboard check but restarted unexpectedly after logout. 6.5.0 verified the supervised wait and sleep path. The live startup parent's post-logout execution remains unobserved. Do not claim the restart has been resolved.
- Establish whether the startup parent reaches its own wait and hold path before attempting ordinary service startup.
- The cause of the 1.70 PID 1 trial reboot remains unidentified. General command entry, job control, native service startup, login and graphical desktop remain unverified.
- Keep root read-only and service callbacks disabled for diagnostic runs; keep a recoverable G4 baseline and verify restoration after startup trials. Retain regression checks and do not sacrifice a working system for an experiment.
- Later work: isolated service startup and writable-filesystem requirements, login and graphics; only then broader G3/Old World ROM and PCI-only hardware research.

## Development and publication rules

- Pause only when the next row or live output group would exceed 46 lines. Count wrapped rows, child output and expected warnings. Avoid forced stops between phases.
- After confirmed 6.0.0, publish GitHub milestone updates after each hardware-confirmed X.5.0 and X.0.0 (e.g. 6.5.0, 7.0.0). Do not publish a hardware pass before evidence is received.
- After confirmed 6.0.0, target 25 offline development tests/iterations between real G3 hardware checkpoints, unless an experiment needs earlier targeted hardware verification. Track actual individual test counts separately from the number of development steps.
- Keep the project public, preserve the existing README credits, and keep the published source free of Apple executables, OS images and raw memory dumps.
- Keep the checkpoint package README first, include copy/paste commands, preserve short stage directories and check commands (`s<number>`, `c.sh`, `c`) and simple y/n prompts where applicable.
- Update this handoff file alongside every scheduled GitHub update. Record the exact confirmed version, source revision or artifact, offline versus hardware results, known failures, recovery status, next test and any changed rules. Keep the detailed history in the changelog rather than growing this handoff indefinitely.

## Resuming in a fresh conversation

1. Read this file and the relevant repository source, changelog and roadmap at the current revision.
2. Obtain the exact newest checkpoint ZIP/source if ahead of GitHub. Verify it before editing; do not rebuild missing changes from guesswork.
3. Identify the last physically confirmed checkpoint and any pending test. If necessary, retrieve the original tester evidence.
4. Continue from the next unconfirmed checkpoint with offline regression testing and the established G4/G3 recovery workflow.
