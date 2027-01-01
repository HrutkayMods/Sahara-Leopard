# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- **10.5.0 WaitPaths completed on the G4.** [EventMap and WaitPaths](CHANGELOG.md#1050-waitpaths) are read-only results. Private `Sahara-Leopard-10.5.0-WaitPaths.zip` SHA-256 `4dd617999e919bf773dd81b9719747a213fff2fdcfdf2ff54077e0d8588de16c` passed 100 offline tests. The G4 verified the recovery copy and the PID 1 and 2 reconstructions. Only the modeled −1 result among the five samples reaches the second vector clear. The first can bypass the wait.
- **10.0.0 BootReturn reported the matching wait PID on the iBook, then rebooted.** The [hardware log](CHANGELOG.md#1000-bootreturn) records the video evidence. S1002 printed 3 through the new descriptor. S1003 and STOP were absent. Exit 46, the number of sleeps, the hold and the reboot caller remain unresolved.
- The post-trial G4 status check confirmed `S1000 STATUS BASELINE`. Preserve the G4 recovery copy and the private package `Sahara-Leopard-10.0.0-BootReturn.zip` SHA-256 `9ff1b2f82f5d4f3452828fe16e3867964ebfee4c0964cfb4895b22df6caa7497`. The package passed 115 offline tests.
- Last supervised pass was 9.7.5 FreshConsole, 14/14 on hardware and 428 offline tests. The 9.5.0 G4 analysis identified a possible launchd fatal-signal path. Timing alone cannot identify a signal.
- Next is 10.7.5 ScalarCheck, pending G4 verification. Compare both clears against scalar stores in memory and inspect VRSAVE setup and restoration. Leave the supervisor installed. A future live trace should distinguish status acceptance from sleep progress.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- The fresh console restored visibility of the wait result in 10.0.0. Determine whether PID 1 entered an error path before attempting normal services.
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
