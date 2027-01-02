# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **[17.0.0 OptionProbe](CHANGELOG.md#1700-optionprobe) passed on the iBook, front end only.** Private `/s1700/fsck` loaded the three Sahara libraries and rejected `-Z` with status 8. No device argument. Mount checks passed and the shell returned. The G4 verified the supervisor and installed only `c.sh` and `fsck` in `/s1700`. No restore required. Keep `/s1600` and `/s1700` as controls.
- **Reproduction.** Private `Sahara1700.zip` SHA-256 `16f2f919091732804c31d0f1c4e34e59496040a991215a1f71539b8941fbc4c4`, 631 offline tests. Private front-end SHA-256 `237854a4832e1c879c7d58ac2576ea4bb81f15698422908c730b4001adbb6f67`. See the [G4 results](CHANGELOG.md#1675-helperargs) and [offline model](diagnostics/option1700.py).
- **Next G4 check.** 17.2.5 HfsOutput is pending. Trace the internal output routine at `0x2460c` before attempting the deferred HFS usage path. Keep both tools inactive during analysis. Verify disk health independently before another normal boot.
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
- Publish GitHub updates only after a hardware-confirmed major version (X.0.0). Include intermediate results in that update. The next publication after 17.0.0 is 18.0.0.
- After confirmed 6.0.0, target 25 offline development tests/iterations between real G3 hardware checkpoints, unless an experiment needs earlier targeted hardware verification. Track actual individual test counts separately from the number of development steps.
- Keep the project public, preserve the existing README credits, and keep the published source free of Apple executables, OS images and raw memory dumps.
- Keep the checkpoint package README first, include copy/paste commands, preserve short stage directories and check commands (`s<number>`, `c.sh`, `c`) and simple y/n prompts where applicable.
- Update this handoff file alongside every scheduled GitHub update. Record the exact confirmed version, source revision or artifact, offline versus hardware results, known failures, recovery status, next test and any changed rules. Keep the detailed history in the changelog rather than growing this handoff indefinitely.

## Resuming in a fresh conversation

1. Read this file and the relevant repository source, changelog and roadmap at the current revision.
2. Obtain the exact newest checkpoint ZIP/source if ahead of GitHub. Verify it before editing; do not rebuild missing changes from guesswork.
3. Identify the last physically confirmed checkpoint and any pending test. If necessary, retrieve the original tester evidence.
4. Continue from the next unconfirmed checkpoint with offline regression testing and the established G4/G3 recovery workflow.
