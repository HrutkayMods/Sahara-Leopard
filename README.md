# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

This is based off of the Sorbet Leopard project by z970. He did the underlying modifications to streamline Leopard for PPC and it is a great foundation to start with. Thank you z970 for your hard work! Link to Sorbet: https://forums.macrumors.com/threads/sorbet-leopard-your-power-mac-unleashed.2300924/

**[1.10 ChildJobJoin passed on the 800 MHz iBook G3](CHANGELOG.md#110-childjobjoin--passed)**

Two Bash jobs retried independently. Their shared follow-up ran when both recovered and stayed off in both failure cases. The shell returned to the prompt. A second run reached the planned stop at `0x000158cc` under the Sahara supervisor. **[1.11 ChildJobMatrix](diagnostics/README.md#111-childjobmatrix) awaits G4 testing.**

Sahara runs an interactive console with its own supervisor at PID 1. On a separate clone, an attempt to start Apple’s original `launchd` stopped producing visible output after root device selection. Its execution as PID 1 remains unconfirmed. Restoring the supervisor brought the console back. System services, login and the desktop are still ahead.

## What runs on the iBook?

The Sahara supervisor stays at PID 1. Each of these tests replaces the diagnostic shell with a guarded copy of `launchd` at PID 2 for one boot. The root volume stays read-only and service callbacks stay disabled.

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

The [test record through 1.11](diagnostics/README.md#private-queue-checkpoints) separates offline simulation, G4 preparation and iBook results. See [1.00 ChildPipeline](diagnostics/README.md#100-childpipeline) for pipeline checks and [1.10 ChildJobJoin](diagnostics/README.md#110-childjobjoin) for job dependencies.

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
