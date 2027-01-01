# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[16.0.0 SysctlProbe](CHANGELOG.md#1600-sysctlprobe) passed on the iBook.** The restored supervisor ran the private helper under shell PID 2. Its three libraries loaded from SaharaCompat07, CPU values were 18 and 9, status was 0, and the read-only root check passed. The shell prompt returned. No PID 1 switch or restore was needed. Private `Sahara1600.zip` SHA-256 `71e919867efe2a10d1f04203a11c04f2b7005edbdaa016870467763ade09e279`, 530 offline tests. Keep `/s1600` as the supervised control.
- **G4 evidence.** 15.2.5, 15.5.0-r2 and 15.7.5 confirmed the loader row and the mount control. Keep the tuple compatibility fix. Private sysctl PPC32 SHA-256 `7efb6a36102a6a66a776c06a6d3193e0edfc795e8e91486d568ca3017ee593a9`. Stock libSystem remains a candidate when the Sahara path is absent.
- **Normal startup remains unresolved.** [15.0.0](CHANGELOG.md#1500-verboseboot) halted after subtype errors and `fsck failed!`. The G4 confirmed restoration. Keep 14.0.0 as the single-user IPv6 control and 11.0.0 as the scalar control. Preserve the offline backup, Desktop recovery copy and original 5.1.0 helper.
- **Next G4 check.** 16.2.5 FsckMap is pending. Inspect the two filesystem tools without running them. Verify disk health independently before another normal boot.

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
- Publish GitHub updates only after a hardware-confirmed major version (X.0.0). Include intermediate results in that update. The next publication after 16.0.0 is 17.0.0.
- After confirmed 6.0.0, target 25 offline development tests/iterations between real G3 hardware checkpoints, unless an experiment needs earlier targeted hardware verification. Track actual individual test counts separately from the number of development steps.
- Keep the project public, preserve the existing README credits, and keep the published source free of Apple executables, OS images and raw memory dumps.
- Keep the checkpoint package README first, include copy/paste commands, preserve short stage directories and check commands (`s<number>`, `c.sh`, `c`) and simple y/n prompts where applicable.
- Update this handoff file alongside every scheduled GitHub update. Record the exact confirmed version, source revision or artifact, offline versus hardware results, known failures, recovery status, next test and any changed rules. Keep the detailed history in the changelog rather than growing this handoff indefinitely.

## Resuming in a fresh conversation

1. Read this file and the relevant repository source, changelog and roadmap at the current revision.
2. Obtain the exact newest checkpoint ZIP/source if ahead of GitHub. Verify it before editing; do not rebuild missing changes from guesswork.
3. Identify the last physically confirmed checkpoint and any pending test. If necessary, retrieve the original tester evidence.
4. Continue from the next unconfirmed checkpoint with offline regression testing and the established G4/G3 recovery workflow.
