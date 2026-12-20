# Sahara Leopard


An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

**Latest hardware result · 0.32-CrossProcess passed on an 800 MHz iBook G3**

Two processes completed a [private Mach request and reply](diagnostics/README.md#032-crossprocess). The child verified the reply and exited. The parent collected its exit status, checked the request queue and exited cleanly. The supervisor recorded a zero wait status and no exception.

The iBook can run an interactive Bash console. Full Leopard startup, system services and the graphical desktop are still ahead. There is no end-user installer yet.

## What runs on the iBook?

A small Sahara supervisor runs as PID 1 and starts a diagnostic shell. Each test replaces the shell for one boot while the root volume stays read-only.

- **[0.31-Series](diagnostics/README.md#031-series)** used a diagnostic copy of `launchd` to complete 16 exchanges within a single process. It deliberately stopped at `0x00007ae0`.
- **[0.32-CrossProcess](diagnostics/README.md#032-crossprocess)** used a standalone PowerPC program as PID 2. It forked a child and exercised communication across two processes without starting `launchd` services. See the [hardware log](CHANGELOG.md) for both results.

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
