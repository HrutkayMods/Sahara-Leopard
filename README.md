# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

**Latest hardware result · 0.40-QueueDrain passed on an 800 MHz iBook G3**

The guarded copy of `launchd` sent three messages to one private port. It received them in order even when a third message arrived while the second was waiting. A final receive timed out as expected. The supervisor reported the [planned stop at `0x0000a420`](CHANGELOG.md#040-queuedrain--passed).

The iBook can run an interactive Bash console. Full Leopard startup, system services and the graphical desktop are still ahead. There is no end-user installer yet.

**In development · [0.41-DetachMember](diagnostics/README.md#041-detachmember)** passed the offline bench. The parent removes the drained port after the client exits and checks that the demand set has no members. Physical confirmation is pending.

## What runs on the iBook?

The Sahara supervisor stays at PID 1. Each of these tests replaces the diagnostic shell with a guarded copy of `launchd` at PID 2 for one boot. The root volume stays read-only and service callbacks stay disabled.

- **[0.33-Handler](diagnostics/README.md#033-handler)** connected a separate client to the private handler and verified the expected rejection of one unknown request.
- **[0.34-HandlerSeries](diagnostics/README.md#034-handlerseries)** matched 16 consecutive requests to their replies across the two processes.
- **[0.35-DemandStatus](diagnostics/README.md#035-demandstatus)** exercised one recognized internal request and reached the deliberate stop at `0x0000a434` after the client exited cleanly.
- **[0.36-IdleMember](diagnostics/README.md#036-idlemember)** verified one idle port and reached the deliberate stop at `0x0000a430`.
- **[0.40-QueueDrain](diagnostics/README.md#040-queuedrain)** exercised the queue cycle, ordering, refill and final timeout together. Versions 0.37–0.39 were checked offline and installed on the G4.

## Explore the source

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
