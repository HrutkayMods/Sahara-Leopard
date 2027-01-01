# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[13.0.0 LoopbackBoot](CHANGELOG.md#1300-loopbackboot) passed on the iBook.** PID 3 under PID 2 accepted `ok` and logged out. `SG UP HOLD` lasted 30 seconds. The parent read `lo0` flags and closed the socket. No address or traffic test. Private ZIP SHA-256 `1fa7df1309eb79dd722bd777141269d69871a1f79ad6fa056e70465a10af8500`, 215 offline tests.
- **Recovery confirmed.** The G4 reported `S1300 STATUS BASELINE` on the FireWire test SSD. Keep the backup disconnected, retain the Desktop recovery copy and preserve the original 5.1.0 helper. Use only the corrected r2 kit for the earlier 12.0.0 QueueBoot control.
- **[12.7.5 LoopbackMap](CHANGELOG.md#1275-loopbackmap) passed on the G4.** Six paths matched, including the successful query branch to `0x8eac`. Private ZIP SHA-256 `9f194f0625a15152bb3ffa478aa5ea3eef04ddb73c27d5c1a646d75016fed0a2`, 275 offline tests.
- **Pending G4 test.** Private `Sahara-Leopard-13.2.5-AddressMap.zip` SHA-256 `db8939ee54fcf9514ced9ecc6b99e04935ddf6300767acc3252b7547eefe6690` passed 300 offline tests. Check the flag setter and proposed IPv4 address record against the local template. Review any unresolved instructions before proceeding. No iBook boot or live network operation is needed.
- Keep [11.0.0](CHANGELOG.md#1100-scalarboot) as the scalar startup control and 9.7.5 as the last supervised pass.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- Preserve the working scalar startup path as a control. The earlier PID 1 error path remains a hypothesis.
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
