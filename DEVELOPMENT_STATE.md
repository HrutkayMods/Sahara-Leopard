# Sahara Leopard — development state

This is the compact handoff record for resuming work across conversations. Read this file, the [hardware log](CHANGELOG.md), [roadmap](ROADMAP.md), and the latest checkpoint source/package before changing code. The Git history and observed hardware results take precedence over recollection. Do not treat an untested build as confirmed.

## Current checkpoint

- Latest physical G3 result: **5.7.0 TraceWait — PASS, 11/11 recent checks and controls matched**.
- Published code and hardware log on main at the time of this handoff: 5.6.0 LoopWait. This initial documentation-only commit records the newer result; it does not publish the 5.7.0 source or replace the normal milestone update.
- Latest test artifact: `Sahara-Leopard-5.7.0-TraceWait.zip`. Recover the exact package and inspect its source, README, prerequisites and test commands before building the next checkpoint.
- Offline verification reported for 5.7.0: 94 tests passed (prior conversation report; not independently rerun for this documentation commit).
- Next planned checkpoint: 5.8.0, followed by continued staged testing toward 6.0.0. Determine its precise implementation from the actual 5.7.0 source and test evidence.

### Physical evidence — 5.7.0 TraceWait

800 MHz iBook G3, restored Sahara supervisor. User supplied a photograph of the completed run.

- S507: plain `sh` rejected before Bash, wait=64.
- S570: dyld loaded the compatibility libraries and called initializers; keyboard shell PID 10, parent 9, terminal flags 111; stderr PID 10.
- Entering `ok` once at S570 confirmed keyboard/PID and returned to the parent.
- S567: wait matched keyboard PID and exit 46 at SP+56.
- S568: `sleep(1)` returned zero 3/3 at one call site.
- S569: PID, status and guard OK; static fork/wait/sleep references ctl=111, key=000.
- S570: keyboard parent returned 57.
- S459: parent tty=111 and read-only mounts verified after relay.
- S509: restart control after 57, PID 14, parent 2, tty=000, wait=47.
- S518: G4 model wait=47, original=8094, trial=811c, hold OK.
- S488: natural EOF PID 15, parent 2, tty=000, wait=0.
- S519: G4 model wait=0, original=8194, trial=811c, hold OK.
- S570: A2 /s193/file ICU=/s189; ProductBuildVersion=9L31b; A2 status=41 marker=yes paths=yes.
- Final line: `S570 END. 11/11 recent and controls matched. Photograph this screen.` The `SaharaG3#` prompt returned.
- Shell job control was unavailable; mount code-signing warnings appeared without preventing this diagnostic from completing.

Reported staging script: `stage570.sh` on G4. G3 command: `source /s570/c.sh; s570 c`. Consult the package for prerequisites and exact staging instructions.

## Project purpose and test architecture

Bring Mac OS X Leopard to unsupported PowerPC G3 Macs, using Sorbet Leopard by z970 as the baseline. The intended final project version is 10.5.10; diagnostic iteration numbers are separate. G3-only support is acceptable initially. Primary target: iBook G3 Sahara, 800 MHz, 640 MB RAM; G4 800 MHz for staging, comparison and recovery.

The standalone Sahara console supervisor currently provides the known recovery baseline at PID 1. The guarded diagnostics exercise modified launchd and child paths under the supervisor; isolated startup trials can temporarily test the native startup chain. Existing work has established IPC queue/handler controls, child waits, local launch-data handling, loader handoff, shell relay and constrained keyboard input. See the hardware log for exact limits and prior failed attempts.

## Open issues / next direction

- 5.0.0 startup reached the single-user Bash keyboard check but restarted unexpectedly after logout. 5.7.0 verifies the supervised parent wait, sleep and saved-state path, not the live startup parent's own post-logout execution. Do not claim the restart has been resolved.
- Continue comparing the startup and supervised programs' import records and post-wait control flow, using the loader trace and S569 reference evidence as a baseline. Establish the live startup parent wait/hold path before attempting ordinary service startup.
- The cause of the 1.70 PID 1 trial reboot remains unidentified. General command entry, job control, native service startup, login and graphical desktop remain unverified.
- Keep root read-only and service callbacks disabled for diagnostic runs; keep a recoverable G4 baseline and verify restoration after startup trials. Retain regression checks and do not sacrifice a working system for an experiment.
- Later work: isolated service startup and writable-filesystem requirements, login and graphics; only then broader G3/Old World ROM and PCI-only hardware research.

## Development and publication rules

- Until 6.0.0 is physically confirmed, keep the existing checkpoint and Git update cadence (10-test intervals between real tests, with exceptions for special tests).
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
