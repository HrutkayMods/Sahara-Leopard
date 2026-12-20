
# Sahara Leopard


An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

**Latest hardware result · 0.30-ReplyPort passed on an 800 MHz iBook G3**

A diagnostic copy of `launchd` sent a request with a [separate private reply port](diagnostics/README.md#030-replyport). The handler used that return address, and the diagnostic received the expected 36-byte error reply on the second port. The supervisor recorded the intended stop at `0x00007adc`. Both ports belonged to one process.

The iBook can run an interactive Bash console. A full Leopard startup, system services and the graphical desktop are still ahead. There is no end-user installer yet.

**In development · [0.31-Series](diagnostics/README.md#031-series)** tests whether the same two ports can handle 16 consecutive requests with distinct IDs. G4 preparation and iBook testing are pending.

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
