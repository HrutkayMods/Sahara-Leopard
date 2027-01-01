# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[12.0.0 QueueBoot](CHANGELOG.md#1200-queueboot) reached `QTS CLOSED HOLD` on the iBook.** The photo shows PID 3 under PID 2 and the operator confirmed a hold of at least 30 seconds. This verifies zero exit, two event registrations and successful close in the bounded trial. It does not establish delivery, signal disposition changes or service startup.
- **Recovery verified.** A separate read-only G4 status report after the trial showed `S1200 STATUS BASELINE` on the FireWire test SSD. Keep the independent backup and G4 recovery copy.
- Private corrected kit `Sahara-Leopard-12.0.0-QueueBoot-r2.zip` SHA-256 `42f4e2348fb40a8802742334b2cd439ba071c954dbd2ca54ef68045cd138d480` passed 190 offline tests. The first checker generated a wrong 5.1.0 reference. Preserve the original SSD files. The two revisions share the same boot helper.
- [11.7.5 QueuePair](CHANGELOG.md#1175-queuepair) passed on the G4. Keep [11.0.0](CHANGELOG.md#1100-scalarboot) as the scalar startup control and 9.7.5 as the last supervised pass.
- Next is the private G4-only 12.2.5 SignalMap check, pending hardware results. Its 225 offline tests passed. SHA-256 `26bed4080924d2388101284b6d865aed7a752c5044405119b06dea61cd4a8c30`. Model the original signal return paths and inspect the proposed sysctl arguments without applying either operation.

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
