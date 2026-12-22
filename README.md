# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

**Latest hardware result · [0.60-FinalDepth passed on an 800 MHz iBook G3](CHANGELOG.md#060-finaldepth--passed)**

A message stayed queued on a private port after the diagnostic removed the port from its set. The old set timed out and a direct receive retrieved the message. After the port rejoined the set, a new message arrived through the set. The port was still the only member and its queue was empty after the last membership check.

The iBook can run an interactive Bash console. The supervisor remains at PID 1 and service callbacks stay disabled. Full Leopard startup, system services and the graphical desktop are still ahead. There is no end-user installer yet.

**[0.61-PostRelease](diagnostics/README.md#061-postrelease) passed offline tests.** A new stop distinguishes a count mismatch after the last membership check from an earlier mismatch. G4 preparation and G3 execution are pending.

## What runs on the iBook?

The Sahara supervisor stays at PID 1. Each of these tests replaces the diagnostic shell with a guarded copy of `launchd` at PID 2 for one boot. The root volume stays read-only and service callbacks stay disabled.

- **[0.33-Handler](diagnostics/README.md#033-handler)** connected a separate client to the private handler and verified the expected rejection of one unknown request.
- **[0.34-HandlerSeries](diagnostics/README.md#034-handlerseries)** matched 16 consecutive requests to their replies across the two processes.
- **[0.35-DemandStatus](diagnostics/README.md#035-demandstatus)** exercised one recognized internal request and reached the deliberate stop at `0x0000a434` after the client exited cleanly.
- **[0.36-IdleMember](diagnostics/README.md#036-idlemember)** verified one idle port and reached the deliberate stop at `0x0000a430`.
- **[0.40-QueueDrain](diagnostics/README.md#040-queuedrain)** exercised the queue cycle, ordering, refill and final timeout together. Versions 0.37–0.39 were checked offline and installed on the G4.
- **[0.50-RejoinConfirm](diagnostics/README.md#050-rejoinconfirm)** checked ordered delivery and membership after rejoining a set.
- **[0.60-FinalDepth](diagnostics/README.md#060-finaldepth)** checked removal with a message waiting and a second delivery after rejoining.

## Explore the source

The [0.41–0.61 test record](diagnostics/README.md#private-queue-checkpoints) distinguishes offline simulation and G4 preparation from the combined 0.50 and 0.60 runs on the iBook.

| Area | What you'll find |
| --- | --- |
| [Supervisor](supervisor/) | Python source that generates the standalone PowerPC console supervisor, plus an instruction simulator |
| [Diagnostics](diagnostics/) | Mach-O inspection, overlay checks, checkpoint preparation and read-only mount checks |
| [Test bench](bench/) | G4 collector, capture verification and PowerPC replay |
| [Hardware log](CHANGELOG.md) | Results from the iBook, including failed runs and fixes |
| [Roadmap](ROADMAP.md) | The next experiment and longer-term hardware goals |

`main` tracks the latest hardware-confirmed milestone. [Development](https://github.com/HrutkayMods/Sahara-Leopard/tree/development) tracks experiments awaiting hardware results.

## Run the offline tests

From the repository root, use a modern Python 3 installation and Bash. The tests use synthetic files and simulation. They need no Mac OS X installation, special hardware or administrator privileges.

```sh
python3 -B -m unittest discover -s diagnostics
python3 -B -m unittest discover -s supervisor
python3 -B -m unittest discover -s bench
```

## Before experimenting on hardware

This repository contains selected project source and tests. It does not include Mac OS X, Apple executables, generated checkpoint binaries or a prepared boot volume. The checkpoint scripts depend on specific earlier lab builds. A stock Leopard disk alone is insufficient. [Read the diagnostic prerequisites](diagnostics/README.md) first.

Keep an independent backup and use a spare test drive. The supervisor starts a privileged console. Never install it on your everyday system or leave a test machine accessible to untrusted users.

## Contributors

- [**Hrutkay Mods**](https://github.com/HrutkayMods) leads the project and tests each milestone on real PowerPC hardware.
- **ChatGPT (OpenAI Codex)** assists with PowerPC instruction analysis, diagnostic code, automated tests and documentation.

## Help with the project

[Open an issue](https://github.com/HrutkayMods/Sahara-Leopard/issues) for a reproducible finding or a hardware question. Include the Mac model, CPU speed, system build, diagnostic version, expected and actual fault addresses, and wait status. Remove serial numbers, usernames and personal paths. Please keep disk images, system binaries and raw memory dumps out of issues and pull requests.
