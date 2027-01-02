# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[18.0.0 UsageProbe](CHANGELOG.md#1800-usageprobe) passed on the iBook.** Private `/s1800/fsck_hfs -Z` loaded the three expected libraries and returned 1. All twelve usage messages matched. Mounts stayed read-only and the shell returned. The helper ran without a device under the recovery supervisor. Keep `/s1600`, `/s1700` and `/s1800` as controls. No PID 1 restore required.
- **Reproduction.** Private `Sahara1800.zip` SHA-256 `2ce9f9e00ddcf88c55e0eec806dacc3405322dfc4903fe247965aebe0cff5b0d`, 724 offline tests. Private helper SHA-256 `6f5a6ff29d9bd906cb4f03a0c3e0e94034ef662461154f3a95cbac667303db55`. See [G4 model](CHANGELOG.md#1775-usagemap) and [public checks](diagnostics/usage1800.py).
- **Next G4 check.** 18.2.5 StartupExec is pending. Inspect the `/s214/launchctl` template around `execvp` and trace references to helper arguments without running either checker. The G3 has tested the two private tools separately. Verify the volume independently before another normal startup.
- **Normal startup remains unresolved.** [15.0.0](CHANGELOG.md#1500-verboseboot) halted after subtype errors and `fsck failed!`. The G4 confirmed restoration. Keep 14.0.0 as the single-user IPv6 control and 11.0.0 as the scalar control. Preserve the offline backup, Desktop recovery copy and original 5.1.0 helper.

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
- Publish GitHub updates only after a hardware-confirmed major version (X.0.0). Include intermediate results in that update. The next publication after 18.0.0 is 19.0.0.
- After confirmed 6.0.0, target 25 offline development tests/iterations between real G3 hardware checkpoints, unless an experiment needs earlier targeted hardware verification. Track actual individual test counts separately from the number of development steps.
- Keep the project public, preserve the existing README credits, and keep the published source free of Apple executables, OS images and raw memory dumps.
- Keep the checkpoint package README first, include copy/paste commands, preserve short stage directories and check commands (`s<number>`, `c.sh`, `c`) and simple y/n prompts where applicable.
- Update this handoff file alongside every scheduled GitHub update. Record the exact confirmed version, source revision or artifact, offline versus hardware results, known failures, recovery status, next test and any changed rules. Keep the detailed history in the changelog rather than growing this handoff indefinitely.

## Resuming in a fresh conversation

1. Read this file and the relevant repository source, changelog and roadmap at the current revision.
2. Obtain the exact newest checkpoint ZIP/source if ahead of GitHub. Verify it before editing; do not rebuild missing changes from guesswork.
3. Identify the last physically confirmed checkpoint and any pending test. If necessary, retrieve the original tester evidence.
4. Continue from the next unconfirmed checkpoint with offline regression testing and the established G4/G3 recovery workflow.
