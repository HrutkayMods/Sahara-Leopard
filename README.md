# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

> **Development branch · 0.26-Loop is awaiting an iBook run.** The next test sends a message to a port owned by the diagnostic process. See the [loopback test plan](diagnostics/README.md#026-loop) or return to [main](https://github.com/HrutkayMods/Sahara-Leopard/tree/main) for confirmed results.

**Latest hardware result · 0.25a-Private**

An 800 MHz iBook G3 reached the private manager and receive-buffer checkpoint in a diagnostic copy of `launchd`. The test stopped at the expected address, `0x00007ac8`. “Private” refers to the isolated manager used by this test.

The iBook can run an interactive Bash console. A full Leopard startup, system services and the graphical desktop are still ahead. There is no end-user installer yet.

## What runs on the iBook?

A small Sahara supervisor runs as PID 1 and starts a diagnostic shell. For the latest tests, a copy of Leopard's `launchd` takes over that shell as PID 2. The supervisor records where execution stops. This lets us test one part of startup at a time while the test volume stays read-only on the G3.

The diagnostic deliberately triggers an exception when it reaches a checkpoint. The address at the top of the screen is the target. The **Fault PC (SRR0)** near the bottom is the actual result. [See the hardware log](CHANGELOG.md) for a case where those addresses differed.

## Explore the source

| Area | What you'll find |
| --- | --- |
| [Supervisor](supervisor/) | Python source that generates the standalone PowerPC console supervisor, plus an instruction simulator |
| [Diagnostics](diagnostics/) | Mach-O inspection, overlay checks, checkpoint preparation and read-only mount checks |
| [Hardware log](CHANGELOG.md) | Results from the iBook, including failed runs and fixes |
| [Roadmap](ROADMAP.md) | The next experiment and longer-term hardware goals |

`main` tracks the latest hardware-confirmed milestone. [Development](https://github.com/HrutkayMods/Sahara-Leopard/tree/development) tracks experiments awaiting hardware results.

## Run the offline tests

From the repository root, use a modern Python 3 installation and Bash. The tests use synthetic files and simulation. They need no Mac OS X installation, special hardware or administrator privileges.

```sh
python3 -B -m unittest discover -s diagnostics
python3 -B -m unittest discover -s supervisor
```

## Before experimenting on hardware

This repository contains selected project source and tests. It does not include Mac OS X, Apple executables, generated checkpoint binaries or a prepared boot volume. The checkpoint scripts depend on specific earlier lab builds. A stock Leopard disk alone is insufficient. [Read the diagnostic prerequisites](diagnostics/README.md) first.

Keep an independent backup and use a spare test drive. The supervisor starts a privileged console. Never install it on your everyday system or leave a test machine accessible to untrusted users.

## Contributors

- [**Hrutkay Mods**](https://github.com/HrutkayMods) leads the project and tests each milestone on real PowerPC hardware.
- **ChatGPT (OpenAI Codex)** assists with PowerPC instruction analysis, diagnostic code, automated tests and documentation.

## Help with the project

[Open an issue](https://github.com/HrutkayMods/Sahara-Leopard/issues) for a reproducible finding or a hardware question. Include the Mac model, CPU speed, system build, diagnostic version, expected and actual fault addresses, and wait status. Remove serial numbers, usernames and personal paths. Please keep disk images, system binaries and raw memory dumps out of issues and pull requests.
