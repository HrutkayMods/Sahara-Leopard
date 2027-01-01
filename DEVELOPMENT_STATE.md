# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **7.0.0 LoopReturn passed 14/14 on the 800 MHz iBook G3.** See the [hardware log](CHANGELOG.md#700-loopreturn) for this run and 6.7.5.
- Private package `Sahara-Leopard-7.0.0-LoopReturn.zip` SHA-256 `dbeb0a291bf625349f42e8f38abd536cdbec39020a003875dfd75b0b92c3d3ae`. Recover this exact ZIP or a newer private checkpoint before changing the installer. All 227 offline tests passed. The [public model](diagnostics/loop700.py) has 19 new instruction tests.
- G4 staging used `bash stage700.sh`. On the G3, `source /s700/c.sh` then `s700 c` produced a fixed parent return of 60 and keyboard parent return of 70. The historical backward branch ran twice. After three sleeps, exit 46 and the guard matched. The wait PID was overwritten by the sleep argument. The read-only root and returned prompt fit on one screen. Preserve the recovery folder, supervisor and earlier stages. No startup trial is armed.
- Next private target is 7.2.5. Exercise two child lifecycles in the same parent with distinct statuses and a fresh wait slot. Keep the keyboard hold bounded. The next scheduled GitHub update follows hardware confirmation of 7.5.0.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- 5.0.0 startup reached the single-user Bash keyboard check but restarted unexpectedly after logout. 7.0.0 verified the bounded supervised loop. The live startup parent's post-logout execution remains unobserved. Do not claim the restart has been resolved.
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
