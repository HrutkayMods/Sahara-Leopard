# Sahara Leopard

An experimental project to bring Mac OS X Leopard to unsupported PowerPC G3 Macintosh computers.

This is based off of the Sorbet Leopard project by z970. He did the underlying modifications to streamline Leopard for PPC and it is a great foundation to start with. Thank you z970 for your hard work! Link to Sorbet: https://forums.macrumors.com/threads/sorbet-leopard-your-power-mac-unleashed.2300924/

**[18.0.0 · The iBook printed all twelve HFS usage messages](CHANGELOG.md#1800-usageprobe)**

The 800 MHz iBook G3 loaded a private copy of `fsck_hfs` and rejected the deliberately invalid option `-Z` with the expected status `1`. The private copy sends its help text directly to standard error. All twelve messages matched, the root stayed read-only and the recovery prompt returned. We supplied no device. Disk health and the cause of the 15.0.0 startup halt remain unresolved.

**[17.0.0 · Leopard’s fsck reached its option parser on the iBook G3](CHANGELOG.md#1700-optionprobe)**

The iBook loaded a private copy of `fsck` with all three expected Sahara libraries. We deliberately gave it an invalid option, `-Z`, and no disk name. It rejected the option, returned the expected status `8` and handed control back to the read-only shell. At this checkpoint the G4 held back `fsck_hfs` for further analysis.

**[16.0.0 · Leopard’s sysctl read the iBook’s CPU type and subtype](CHANGELOG.md#1600-sysctlprobe)**

A private copy of `sysctl` ran under the Sahara supervisor on the 800 MHz iBook G3. It loaded all three expected Sahara libraries, reported CPU type `18` and subtype `9`, and exited with status `0`. The root volume stayed read-only.

**[15.0.0 · The iBook reached normal System startup](CHANGELOG.md#1500-verboseboot)**

The 800 MHz iBook G3 started the modified Apple `launchd` at PID 1 and loaded `launchctl` with `bootstrap -S System`. It reached the point where Leopard applies system settings and checks the disk. Repeated CPU-subtype errors appeared, followed by `fsck failed!` and `CPU halted`. We have yet to identify which executable or library the loader rejected. The disk's condition is still unknown.

**[14.0.0 · The iBook read the loopback flags through an IPv6 socket](CHANGELOG.md#1400-ipv6boot)**

After the single-user shell logged out, its parent opened an IPv6 datagram socket, read the flags for `lo0` and closed the socket. The iBook displayed `6G UP HOLD` for 30 seconds. The G4 then verified that the recovery supervisor was back in place.

This matches the [13.0.0 IPv4 result](CHANGELOG.md#1300-loopbackboot). Both checks found the loopback interface up. Neither checked for assigned addresses or sent packets.

**[12.0.0 · The iBook registered two events after logout](CHANGELOG.md#1200-queueboot)**

The 800 MHz iBook G3 displayed `QTS CLOSED HOLD` and stayed there for **at least 30 seconds**. After the single-user shell exited with status 0, its parent opened an event queue, registered a 60-second one-shot timer and a watch for `SIGTERM`, then closed the queue. The trial ended before changing signal handling or starting services. Event delivery remains untested.

## What runs on the iBook?

The 800 MHz iBook G3 runs Leopard build `9L31b` from a FireWire test disk. Two read-only console paths worked. A separate verbose boot tested how far normal startup could go.

| Startup path | What worked on the iBook | Where it stopped |
| --- | --- | --- |
| Sahara supervisor at PID 1 | [8.5.0](CHANGELOG.md#850-twokeys) accepted keyboard input in two consecutive login shells. In [9.7.5](CHANGELOG.md#975-freshconsole), the parent replaced its own closed output, reported the child PID, slept three times and returned to the recovery shell. [16.0.0](CHANGELOG.md#1600-sysctlprobe) read both CPU values with a private `sysctl`. [17.0.0](CHANGELOG.md#1700-optionprobe) reached the `fsck` option parser with no device argument. [18.0.0](CHANGELOG.md#1800-usageprobe) separately verified the private `fsck_hfs` usage output. | The supervisor returned to `SaharaG3#` with the root still read-only. |
| Modified Apple launchd at PID 1, single-user mode | [5.0.0](CHANGELOG.md#500-bootconsole) and [9.0.0](CHANGELOG.md#900-boottrace) reached the keyboard shell. [10.0.0](CHANGELOG.md#1000-bootreturn) printed the wait PID before restarting. [11.0.0](CHANGELOG.md#1100-scalarboot) verified the shell exit and all five sleeps. [12.0.0](CHANGELOG.md#1200-queueboot) registered both events and closed the queue. [13.0.0](CHANGELOG.md#1300-loopbackboot) and [14.0.0](CHANGELOG.md#1400-ipv6boot) read the `lo0` flags through IPv4 and IPv6 sockets respectively. | Each boot ran a separate diagnostic. 14.0.0 held after the flags check. |
| Modified Apple launchd at PID 1, normal mode | [15.0.0](CHANGELOG.md#1500-verboseboot) accepted the four System arguments and loaded `/s400/launchctl` without a keyboard prompt. | The filesystem check stage ended in a halt before graphical login. |

General command entry, job control, normal service startup, the graphical login window and the Leopard desktop remain unverified.

<details>
<summary>Earlier queue and handler tests through 0.80</summary>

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

</details>

## Explore the source

The [18.0.0 offline model](diagnostics/usage1800.py) compares the HFS usage result and models the original logger’s retry loop. Run the [25 synthetic tests](diagnostics/test_usage1800.py) from `diagnostics` with `python3 -m unittest test_usage1800`.

The [17.0.0 offline model](diagnostics/option1700.py) checks the front-end result, HFS argument layout and the G4 decision to defer the helper. Run the [25 synthetic tests](diagnostics/test_option1700.py) from `diagnostics` with `python3 -m unittest test_option1700`.

The [16.0.0 offline checks](diagnostics/sysctl1600.py) compare PowerPC subtypes, loaded paths, CPU values, exit status and mount listings. Run the [25 synthetic tests](diagnostics/test_sysctl1600.py) from `diagnostics` with `python3 -m unittest test_sysctl1600`.

The [15.0.0 helper model](diagnostics/boot1500.py) and [25 synthetic tests](diagnostics/test_boot1500.py) separate helper failures from disk-health conclusions and inspect PowerPC Mach-O metadata in memory.

The [14.0.0 IPv6 simulation](diagnostics/boot1400.py) and [25 tests](diagnostics/test_boot1400.py) check socket handling, loopback flags and hold markers. Compare the [13.0.0 IPv4 simulation](diagnostics/boot1300.py) and [tests](diagnostics/test_boot1300.py).

The [12.5.0 hostname model](diagnostics/hostname1250.py) and [tests](diagnostics/test_hostname1250.py) trace the signal and hostname arguments through the first socket boundary. The [12.0.0 simulation](diagnostics/boot1200.py) and [tests](diagnostics/test_boot1200.py) check the markers, failure paths and queue cleanup. The [11.5.0 queue model](diagnostics/queue1150.py) and [tests](diagnostics/test_queue1150.py) decode event arguments from synthetic PowerPC instructions. The [11.0.0 trace model](diagnostics/boot1100.py) and [tests](diagnostics/test_boot1100.py) show what each character of `K12345 HOLD` verifies. The [10.5.0 branch model](diagnostics/event1050.py) and [tests](diagnostics/test_event1050.py) distinguish the possible paths in PID 1. The [10.0.0 offline model](diagnostics/boot1000.py) and [tests](diagnostics/test_boot1000.py) show why the wait PID alone cannot establish the exit status. The [PowerPC path analysis](diagnostics/path950.py) and [synthetic tests](diagnostics/test_path950.py) cover the G4 investigation through 9.5.0. The [offline PowerPC model](diagnostics/loop700.py) and [instruction tests](diagnostics/test_loop700.py) cover the supervised keyboard parents through 8.5.0. The [console comparison](diagnostics/README.md#140-consolecompare), [handoff](diagnostics/README.md#130-consolehandoff) and [guarded checkpoints](diagnostics/README.md#private-queue-checkpoints) answer different questions. The hardware log separates iBook results from G4 preparation and offline checks.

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
