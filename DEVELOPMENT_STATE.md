# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **6.0.0 LazyWait passed 16/16 on the iBook G3.** See the [hardware log](CHANGELOG.md#600-lazywait) for the video and photo results, including 5.7.0 through 5.9.0.
- Private package `Sahara-Leopard-6.0.0-LazyWait.zip` SHA-256 `29b011ffc5b9164dafee55c5490fd64c6ba29c5121e8b4fcefc55cfe716c14d1`. Recover this exact ZIP or a newer verified private checkpoint before changing the installer. All 127 offline tests passed on recheck. The [public subset](diagnostics/lazy600.py) reproduces the PPC routine with eight standalone model tests.
- G4 staging used `bash stage600.sh`. On the restored supervisor, `source /s600/c.sh` then `s600 c` returned 60 from the fixed-child parent and 59 from the separate keyboard parent. Root remained read-only, recovery checks passed and the prompt returned. Preserve the G4 recovery folder and earlier stages. No startup trial is armed.
- Next private target is 6.2.5 after 25 development steps. Combine the keyboard child with the verified lazy stubs under Sahara. Keep a bounded hold, test failure paths and pause for photos within 46 lines including live output. Next scheduled public update is 6.5.0 after hardware evidence.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- 5.0.0 startup reached the single-user Bash keyboard check but restarted unexpectedly after logout. 6.0.0 verifies the supervised parent wait, sleep and saved-state path, not the live startup parent's own post-logout execution. Do not claim the restart has been resolved.
- Establish whether the startup parent reaches its own wait and hold path before attempting ordinary service startup.
- The cause of the 1.70 PID 1 trial reboot remains unidentified. General command entry, job control, native service startup, login and graphical desktop remain unverified.
- Keep root read-only and service callbacks disabled for diagnostic runs; keep a recoverable G4 baseline and verify restoration after startup trials. Retain regression checks and do not sacrifice a working system for an experiment.
- Later work: isolated service startup and writable-filesystem requirements, login and graphics; only then broader G3/Old World ROM and PCI-only hardware research.

## Development and publication rules

- Pause for photographs at most every 46 lines. Account for direct child and loader output. Video was an exception for 6.0.0.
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
