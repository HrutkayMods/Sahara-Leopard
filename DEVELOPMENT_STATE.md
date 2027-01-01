# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[11.5.0 QueueMap](CHANGELOG.md#1150-queuemap) completed on the G4.** Private `Sahara-Leopard-11.5.0-QueueMap.zip` SHA-256 `df14e35a2f452ef2da71b88d678e8d81bd39c45ff958da68c0b9e331010d1801` passed 175 offline checks. [ReturnMap](CHANGELOG.md#1125-returnmap) found that exit 0 alone reaches the original queue setup. QueueMap matched the timer and signal-watch arguments for both simulated descriptors. The G4 verified the recovery copy twice.
- **[11.0.0 ScalarBoot](CHANGELOG.md#1100-scalarboot) reached `K12345 HOLD` on the iBook, per the operator.** This confirms the PID match, exit 46, five sleep returns and final guard checks. The operator observed at least 30 seconds at the marker, then powered off manually. The earlier reboot cause remains unresolved.
- **Recovery verified.** A separate read-only G4 status report returned `S1100 STATUS BASELINE` on the FireWire test SSD. Preserve the G4 recovery copy.
- Private `Sahara-Leopard-11.0.0-ScalarBoot.zip` SHA-256 `499e3dab55937103ae860afbab99bb9fd7e3de64bd713a3351d4c6b6de25e329` passed 140 offline tests. The [G4 comparison](CHANGELOG.md#1075-scalarcheck) passed 40 paired cases. The startup trial changed the clear loops, VRSAVE handling and console timing together.
- Last supervised pass was 9.7.5 FreshConsole, 14/14. Next is 11.7.5 QueuePair, pending G4 testing. Check both registrations in an isolated process on the G4 and close the queue before proceeding. Keep normal services disabled.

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
