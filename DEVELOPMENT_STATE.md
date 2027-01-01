# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **9.5.0 PathCheck completed on the G4.** [Hardware log](CHANGELOG.md#950-pathcheck). The in-memory 9.0.0 images matched preflight. Console replacement and a possible SIGILL handler route to reboot are separate leads. The live wait, signal and reboot caller remain unknown.
- Private package `Sahara-Leopard-9.5.0-PathCheck.zip` SHA-256 `0b6c6874601369a4108a55c7832ea7a4567d44b239c84da400dd090b7531e369`. The suite passed 50 offline tests. Earlier 9.2.5 located the calls on the G4.
- Last iBook boot was 9.0.0. The shell accepted input and the hold failed. The subsequent G4 status confirmed `S900 STATUS BASELINE`. Keep the 9.0.0 recovery tools and G4 Desktop backup. Last supervised pass was 8.7.5 WaitTrace, 14/14.
- Next is 9.7.5 FreshConsole under the restored supervisor. After collecting the keyboard child, close only the test parent's stdout, verify EBADF, then reopen the console for the wait and sleep markers. The private ZIP passed 428 offline tests. SHA-256 `ea9aedef8dba4dd4bd8fa04de5121ad5439c48e830acf3981271a9bdc74d5f24`. Hardware result pending. Keep the boot chain unchanged.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- Both 5.0.0 and 9.0.0 rebooted after logout. Establish whether the startup parent can still report after console setup and whether PID 1 entered an error path before attempting normal services.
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
