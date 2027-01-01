# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[14.0.0 IPv6Boot](CHANGELOG.md#1400-ipv6boot) passed on the iBook.** PID 3 under PID 2 accepted `ok` and logged out. `6G UP HOLD` lasted 30 seconds. The IPv6 socket, flags query and close succeeded. No live address or traffic test. Private ZIP SHA-256 `6bd90504a536bf246fe1c950cd1e9c70180f5d3cd33d856abe01d7dd54fb27dd`, 240 offline tests.
- **Recovery confirmed.** The G4 reported `S1400 STATUS BASELINE` on the FireWire test SSD. Keep the backup disconnected, retain the Desktop recovery copy and preserve the original 5.1.0 helper. Keep 13.0.0 as the IPv4 control and use the corrected r2 kit for 12.0.0.
- **G4 checks confirmed through [13.7.5](CHANGELOG.md#1375-ipv6address).** The template proposes `127.0.0.1/8` and `::1/128`, then `fopen("/etc/sysctl.conf", "r")`. No settings were applied.
- **Pending G4 test.** Private `Sahara-Leopard-14.2.5-ConfigMap.zip` SHA-256 `1b3a3d4dd312ec23585ce28a18d8d7481bdafe236a0afed522531dab2ec33570` passed 375 offline tests. Trace file handling and resolve the next stat argument from the template. No iBook boot or live configuration access is needed.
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
- Publish GitHub updates only after a hardware-confirmed major version (X.0.0). Include intermediate results in that update. The next publication after 14.0.0 is 15.0.0.
- After confirmed 6.0.0, target 25 offline development tests/iterations between real G3 hardware checkpoints, unless an experiment needs earlier targeted hardware verification. Track actual individual test counts separately from the number of development steps.
- Keep the project public, preserve the existing README credits, and keep the published source free of Apple executables, OS images and raw memory dumps.
- Keep the checkpoint package README first, include copy/paste commands, preserve short stage directories and check commands (`s<number>`, `c.sh`, `c`) and simple y/n prompts where applicable.
- Update this handoff file alongside every scheduled GitHub update. Record the exact confirmed version, source revision or artifact, offline versus hardware results, known failures, recovery status, next test and any changed rules. Keep the detailed history in the changelog rather than growing this handoff indefinitely.

## Resuming in a fresh conversation

1. Read this file and the relevant repository source, changelog and roadmap at the current revision.
2. Obtain the exact newest checkpoint ZIP/source if ahead of GitHub. Verify it before editing; do not rebuild missing changes from guesswork.
3. Identify the last physically confirmed checkpoint and any pending test. If necessary, retrieve the original tester evidence.
4. Continue from the next unconfirmed checkpoint with offline regression testing and the established G4/G3 recovery workflow.
