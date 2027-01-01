# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

This is based off of the Sorbet Leopard project by z970. He did the underlying modifications to streamline Leopard for PPC and it is a great foundation to start with. Thank you z970 for your hard work! Link to Sorbet: https://forums.macrumors.com/threads/sorbet-leopard-your-power-mac-unleashed.2300924/

**[8.5.0 · Two successive logins accepted keyboard input on the iBook G3](CHANGELOG.md#850-twokeys)**

The iBook passed 14/14 checks under the restored Sahara supervisor. After the first shell accepted `ok` and logged out, the same parent waited three seconds and started a fresh login shell. It accepted `go` on the same terminal. The parent verified exits 46 and 47, returned 85 and left the root read-only.

During [5.0.0](CHANGELOG.md#500-bootconsole), the single-user shell accepted keyboard input and logged out. The iBook then restarted unexpectedly. We still need to establish whether the startup parent reached its wait loop. General command entry, job control, normal service startup and a desktop remain unverified.

The [hardware log](CHANGELOG.md) covers results through 8.5.0. The [offline PowerPC model](diagnostics/loop700.py) and [instruction tests](diagnostics/test_loop700.py) cover both child waits, the bounded hold and the second executable handoff. The [published console diagnostics](diagnostics/README.md#410-through-430) cover builds through 4.3.0.

## What runs on the iBook?

In the earlier tests below, the Sahara supervisor stays at PID 1. Each of these tests replaces the diagnostic shell with a guarded copy of `launchd` at PID 2 for one boot. The root volume stays read-only and service callbacks stay disabled.

- **[0.33-Handler](diagnostics/README.md#033-handler)** connected a separate client to the private handler and verified the expected rejection of one unknown request.
- **[0.34-HandlerSeries](diagnostics/README.md#034-handlerseries)** matched 16 consecutive requests to their replies across the two processes.
- **[0.35-DemandStatus](diagnostics/README.md#035-demandstatus)** exercised one recognized internal request and reached the deliberate stop at `0x0000a434` after the client exited cleanly.
- **[0.36-IdleMember](diagnostics/README.md#036-idlemember)** verified one idle port and reached the deliberate stop at `0x0000a430`.
- **[0.40-QueueDrain](diagnostics/README.md#040-queuedrain)** exercised the queue cycle, ordering, refill and final timeout together. Versions 0.37–0.39 were checked offline and installed on the G4.
- **[0.50-RejoinConfirm](diagnostics/README.md#050-rejoinconfirm)** checked ordered delivery and membership after rejoining a set.
- **[0.60-FinalDepth](diagnostics/README.md#060-finaldepth)** checked removal with a message waiting and a second delivery after rejoining.
- **[0.70-QueueIsolation](diagnostics/README.md#070-queueisolation)** verified queue depth and membership around port removal and direct receipt.
- **[0.80-ChildStatus](diagnostics/README.md#080-childstatus)** checked both Bash child results before replacing the shell with the verified diagnostic.

## Explore the source

The [console comparison](diagnostics/README.md#140-consolecompare), [handoff](diagnostics/README.md#130-consolehandoff) and [guarded checkpoints](diagnostics/README.md#private-queue-checkpoints) answer different questions. The hardware log separates iBook results from G4 preparation and offline checks.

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
- [**z970 aka zgxSystems**](https://github.com/zgxSystems) created Sorbet Leopard, the foundation of this project

## Help with the project

[Open an issue](https://github.com/HrutkayMods/Sahara-Leopard/issues) for a reproducible finding or a hardware question. Include the Mac model, CPU speed, system build, diagnostic version, expected and actual fault addresses, and wait status. Remove serial numbers, usernames and personal paths. Please keep disk images, system binaries and raw memory dumps out of issues and pull requests.
