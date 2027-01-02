# Hardware log

The G3 results cover one 800 MHz iBook. G4 preparation and offline testing are recorded separately. Other G3 models remain unverified.

## 18.0.0 UsageProbe

**The 800 MHz iBook G3 printed all twelve expected HFS usage messages.** Shell PID 2 ran under the Sahara supervisor at PID 1 with the root mounted read-only. The operator sourced `/s1800/c.sh` and ran `s1800 c`.

| Observation | Result |
| --- | --- |
| Loaded images | `/s1800/fsck_hfs` and the private `libgcc_s.1.dylib`, `libSystem.B.dylib` and `libmathCommon.A.dylib` from `/SaharaCompat07/patched` |
| Invalid option | `/s1800/fsck_hfs: illegal option -- Z`, followed by all twelve usage messages and the expected status `1` |
| Recovery | `S1800 END. 12/12 usage messages, private libraries and mounts OK.` followed by `SaharaG3#` |

The private helper uses the subtype-0 PPC32 slice and redirects twelve usage calls to the existing `fprintf` stub. Kernel code-signing notices appeared during the completed run. The script compared the full captured help text and the mount listings before and after the command. The G3 ran the helper directly, separately from the [17.0.0 front end](#1700-optionprobe). No device argument, filesystem check, repair, or normal boot was involved. The original logging path remains untested on hardware.

The private package passed 724 offline tests. The [public model](diagnostics/usage1800.py) has [25 synthetic tests](diagnostics/test_usage1800.py).

## 17.7.5 UsageMap

The G4 modeled twelve direct calls to `fprintf` at `0x260f4` followed by `exit(1)`. Reversing the edits restored the reference slice byte for byte. In the separate model of the original logger, persistent error 30 produced 60 deferred open attempts and 60 one-second sleep requests. Success on attempt 60 gave 59 sleeps. Errors 2 and 13 stopped after one attempt. These counts assume the forked child reaches the loop. They are simulated counts, not elapsed time measured on the iBook.

## 17.5.0 LogPaths

The G4 found append mode and a second open site in the exit handler. In the setup model, if the initial open fails and buffer allocation succeeds, the program reaches exit-handler registration without starting a worker. With the exit guard clear, a root process can fork a child to retry the log open.

## 17.2.5 HfsOutput

The G4 traced the original usage printer at `0x2460c` to code that can open `/var/log/fsck_hfs.log`. The three G4 scans inspected files as data. None ran a checker or opened its log.

## 17.0.0 OptionProbe

**The private fsck front end passed its invalid-option test on the 800 MHz iBook G3.** The G4 staged only `/s1700/c.sh` and `/s1700/fsck`. The recovery supervisor remained at PID 1. The iBook ran the test in shell PID 2 with a read-only root.

| Observation | Result |
| --- | --- |
| Loader | `/s1700/fsck` plus `libgcc_s.1.dylib`, `libSystem.B.dylib` and `libmathCommon.A.dylib` from `/SaharaCompat07/patched` |
| Deliberately invalid option | `/s1700/fsck: illegal option -- Z` followed by `fsck: ? option?` |
| Exit and recovery | Expected status `8`, unchanged read-only mounts, `S1700 END. Front only.` and return to `SaharaG3#` |

The G4 saw twelve calls to an internal routine at `0x2460c` in the HFS usage path before a call to exit with argument 1. The scanner could not verify the routine’s effects, so it omitted `fsck_hfs`. No device was supplied and no volume was checked. The test does not identify the image rejected during 15.0.0. Kernel code-signing notices appeared during the completed run.

The private package passed 631 offline tests. The [public model](diagnostics/option1700.py) has [25 tests](diagnostics/test_option1700.py). The next step is to trace the HFS output routine on the G4.

## 16.7.5 HelperArgs

The G4 modeled HFS arguments with a symbolic device. The front end omits the option buffer at lengths zero and one and includes it at lengths two through seven. The model checked all 256 normal exits and seven other wait samples at the intermediate store at `0x5140`. Later code can change the result. Both option lists exclude `Z`. The startup template contains `fsck`, `-p` and `-fy`. Those strings alone cannot identify the commands used during 15.0.0.

## 16.5.0 ExecMap

In the G4 listing, the path formatted at `0x50c4` and the path passed to `execv` at `0x5118` share the same stack buffer. With HFS as the filesystem type, the template gives `/sbin/fsck_hfs`. Changing PATH alone would leave that absolute path unchanged.

## 16.2.5 FsckMap

The G4 verified both installed 16.0.0 files and inspected the stock PPC32 slices of `fsck` and `fsck_hfs`. It found direct sites for option parsing in both images and for `vfork`, `execv` and `waitpid` in the front end. Neither program ran during these three G4 scans.

## 16.0.0 SysctlProbe

**The 800 MHz iBook G3 ran a private copy of Leopard’s `sysctl` under the restored Sahara supervisor.** The photograph shows shell PID 2 under PID 1, a read-only root and the following results.

| Check | iBook result |
| --- | --- |
| Executable | `/s1600/sysctl` |
| Libraries loaded from `/SaharaCompat07/patched` | `libgcc_s.1.dylib`, `libSystem.B.dylib` and `libmathCommon.A.dylib` |
| `hw.cputype`, then `hw.cpusubtype` | `18`, then `9` |
| Child exit and console | Status `0`, `S1600 END`, unchanged read-only mounts and return to `SaharaG3#` |

The kernel printed `cs_invalid_page` messages for the mount listings and the private utility. The query completed. The trial changed the CPU subtype of a private PPC32 slice and used the Sahara library search path. It did not replace the stock tool or exercise settings writes, filesystem checks or a normal boot. The exact image rejected in 15.0.0 remains unidentified.

The private suite passed 530 offline tests. The separate [public model](diagnostics/sysctl1600.py) has [25 synthetic tests](diagnostics/test_sysctl1600.py).

## 15.7.5 SliceMatch

On the G4, modeling subtype 0 for the five stock PPC32 helpers preserved the checked code and dependencies. Reversing that field reproduced all five source slices. The modeled `mount` matched the working SaharaMount24 slice byte for byte. For `sysctl`, `fsck` and `fsck_hfs`, the model found no excluded subtype with the Sahara library paths. Stock `libSystem.B.dylib` remained excluded. The mount tools have additional dependencies. No helper ran during this scan.

## 15.5.0 SubtypeCheck

The first G4 run stopped because its Python tuples lacked `index`. Revision 2 used a bounded scan and completed. The SSD loader contained a PowerPC table at slice offset 196104 with a 750 row of `(9, 0)`. All five stock helpers had subtype 10. The stock and working `mount` PPC32 slices differed only in this field. The stock libutil path was skipped.

## 15.2.5 HelperMap

The restored G4 test volume passed the supervisor checks. The scan inspected 15 images. Stock `sysctl`, `fsck`, `fsck_hfs`, `mount` and `mount_hfs` showed no selected vector or VRSAVE hits. This limited scan cannot establish full G3 compatibility.

## 15.0.0 VerboseBoot

**The 800 MHz iBook G3 reached normal System bootstrap, then halted during the filesystem check stage.** This was a real startup attempt with no deliberate diagnostic hold.

| Evidence from the recording | What it establishes |
| --- | --- |
| `S1500 A`, `B` and dyld loading `/sbin/launchd.s400` | The PID 1 wrapper accepted normal startup and the modified launchd loaded. |
| `S1500 C`, parent PID 1, argc 4 and `S1500 D` | The child received `/sbin/lctl.400 bootstrap -S System` without lowercase `-s`. |
| dyld loaded `/s400/launchctl` and called the CoreFoundation initializer | Execution continued past the argument marker. |
| Repeated `dyld: incompatible cpu-subtype` and `launchctl.c:3033` messages naming `fwexec(sysctl_tool, true)` | Startup reached the settings loop. The helper calls reported failure. |
| Two more subtype messages, `fsck failed!`, disk sync, `done`, `CPU halted` | The normal boot stopped here. No login window or desktop was observed. |

In Apple's [settings loop](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L3003-L3038), a failed helper can be followed by another attempt. The [helper and filesystem check code](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L2728-L2798) uses `execvp` and waits for a successful exit. The final messages fit the normal check and fallback both failing. The video does not identify the rejected image, establish that an HFS check ran or diagnose disk corruption.

The G4 verified its recovery copy, 331 references, 40 scalar checks and the normal branch to `0x8194` before startup. The private boot suite passed 265 tests. After the halt, the G4 reported `S1500 STATUS BASELINE` on the same FireWire test volume. This confirms the supervisor is back in place and the trial paths are clear. Filesystem health remains unverified. The [offline model](diagnostics/boot1500.py) and [tests](diagnostics/test_boot1500.py) use synthetic inputs.

## 14.7.5 StartupArgs

The G4 matched both argument vectors and both System mode outcomes. The FireWire volume had `sysctl.conf` and `rc.netboot`. The survey found no `rc.cdrom`, `rc.server` or `fstab`. File presence alone does not establish which commands ran.

## 14.5.0 NormalMap

The G4 matched four modeled routes. Normal mode selected the queue call at `0x8194` in the template and the hold at `0x811c` in the previous diagnostic. Both single-user cases selected `0x805c`.

## 14.2.5 ConfigMap

The G4 matched 15 simulated file paths and resolved the next stat argument to `/etc/rc.cdrom`. The model left settings untouched.

## 14.0.0 IPv6Boot

**The 800 MHz iBook G3 displayed `6G UP HOLD` for 30 seconds.** With root mounted read-only, the keyboard shell reported PID 3, parent 2, `tty=111` and stderr PID 3. It accepted `ok` and logged out. The G4 subsequently reported **`S1400 STATUS BASELINE`** on the FireWire test SSD.

| Marker | What the parent verified |
| --- | --- |
| `6` | The child PID matched, the wait status was zero and an IPv6 datagram socket opened. |
| `G` | The `SIOCGIFFLAGS` request for `lo0` returned zero. |
| `UP HOLD` | Close returned zero. The saved values, guards and interface name passed. Both `IFF_LOOPBACK` and `IFF_UP` were set. The parent entered the deliberate hold. |

The 497-byte parent trace differs from the IPv4 control in two bytes. The socket family changed from 2 to 30 and the first marker changed from `S` to `6`. The keyboard helper has its own version label. The trial did not assign an address, verify `::1`, send packets, process settings or start services. The private boot suite passed 240 offline tests. The [public simulation](diagnostics/boot1400.py) and [25 tests](diagnostics/test_boot1400.py) use synthetic inputs.

## 13.7.5 IPv6Address

The G4 resolved the pointer at `0xc5dc` to `_in6addr_loopback`. All six modeled 120-byte records matched across three descriptors and two address fixtures. The proposed loopback request uses `::1/128` and two infinite lifetimes. The three exit paths reached `0x85c8` on address error, `0x85f8` on close error and `0x8618` on success. The next call at `0x8658` would open `/etc/sysctl.conf` in mode `r`. The G4 reached `S1375 END` without opening that file. The private suite passed 350 offline tests.

## 13.5.0 IPv6Map

The G4 matched both 32-byte `lo0` records and all 28 simulated paths for the IPv6 socket and flag requests. The model assumed the saved pointers from the successful IPv4 route. The success path reached `0x8544` before clearing a 120-byte address record. The G4 reached `S1350 END`. The private suite passed 325 offline tests.

## 13.2.5 AddressMap

The G4 reached `S1325 END` after matching 24 simulated flag updates, three IPv4 records and three result paths. The original code would set the UP bit and request `127.0.0.1` with mask `255.0.0.0`. A successful close leads to IPv6 setup at `0x8474`. The private suite passed 300 offline tests.

All three G4 checks modeled the local template without making a live interface change. Compare the [launchctl setup sequence](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L2664-L2725).

## 13.0.0 LoopbackBoot

**The iBook displayed `SG UP HOLD` for 30 seconds after logout.** With the root mounted read-only, the shell reported PID 3, parent 2, `tty=111` and stderr PID 3. It accepted the single reply `ok` and logged out.

| Marker | What the parent checked |
| --- | --- |
| `S` | The wait PID matched and the shell exited with status zero. An IPv4 datagram socket opened. |
| `G` | The `SIOCGIFFLAGS` query for `lo0` returned zero. |
| `UP HOLD` | Close returned zero. The saved PID, wait status, guards and interface name passed their checks. Both `IFF_LOOPBACK` and `IFF_UP` were set. The parent entered the deliberate hold. |

The G4 subsequently reported **`S1300 STATUS BASELINE`** on the FireWire test volume. This boot used a separate probe from 12.0.0. It did not change flags, verify an assigned address, send traffic or start services. The private boot kit passed 215 offline tests. The [public model](diagnostics/boot1300.py) and [25 synthetic tests](diagnostics/test_boot1300.py) cover the read-only probe, cleanup and failure paths.

## 12.7.5 LoopbackMap

The G4 checked the recovery copy twice, matched all 256 original exit cases, five event paths, signal arguments and hostname data, then reached `S1275 END`. All six simulated socket and flag-query paths matched.

| Simulated result | Cases | Next instruction |
| --- | --- | --- |
| Socket failed | 1 | `0x8474`, no query |
| Query failed on descriptor 3 or 19 | 2 | `0x83b8` |
| Query succeeded on descriptor 0, 3 or 19 | 3 | `0x8eac` |

The query at `0x8370` uses request `0xc0206911` and the record at SP+120. On success the original code loads the flags, sets bit 0 in memory and prepares a separate request at `0x8ec8`. The scanner made no live socket or interface calls. The private kit passed 275 offline tests. See the [request definitions](https://github.com/apple-oss-distributions/xnu/blob/xnu-1228.15.4/bsd/sys/sockio.h#L96-L110) and [launchctl setup sequence](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L2664-L2686).

## 12.5.0 HostnameMap

**The G4 matched the proposed hostname to `CTL_KERN/KERN_HOSTNAME`.** The original launchctl template builds address `0xbff8` in r9. The instructions at `0x8040` through `0x804c` copy the two words `(1, 10)` to SP+64 and SP+68. The proposed value at `0xb9b4` is `localhost` plus its terminating NUL, ten bytes in total. These are static arguments from the local image. The G4 never applied them.

| Simulated sysctl return | Boundary reached |
| --- | --- |
| −1 | Stopped at `0x8314` before the local call to `0x6490` |
| 0 | Prepared `lo0` with zero padding, assuming r31 stayed zero. Stopped at `0x8354` before `socket(2, 2, 0)` |

The G4 verified the recovery copy twice, matched the earlier 256 exit cases and five queue paths, and printed `S1250 END`. The scanner made no signal, sysctl or network calls. The private kit passed 250 offline tests. The [public model](diagnostics/hostname1250.py) and [50 tests](diagnostics/test_hostname1250.py) use synthetic inputs for both G4 checkpoints. Compare the [kernel name definitions](https://github.com/apple-oss-distributions/xnu/blob/xnu-1228.15.4/bsd/sys/sysctl.h) and Apple's [loopback setup](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L2665-L2676).

## 12.2.5 SignalMap

The G4 traced the original `signal(15, 1)` request at `0x82a4`. A simulated error stopped at `0x82cc` before the local call. Three simulated success cases reached the six arguments for `sysctl` at `0x82ec`. The scanner matched the proposed value to `localhost` but had yet to resolve the pair at SP+64. In 12.5.0 the scanner followed the two loads in the current stack frame.

The recovery copy matched twice. The report reached `S1225 END` without changing signal handling or system settings. The kit passed 225 offline tests. See Apple's [corresponding startup sequence](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L1390-L1408).

## 12.0.0 QueueBoot

**The iBook reached `QTS CLOSED HOLD` and remained there for at least 30 seconds.** The startup marker matched all five arguments. The console showed a read-only root and shell PID 3 under parent PID 2 with `tty=111`. The shell accepted `ok` and logged out.

| Marker | What the startup parent checked |
| --- | --- |
| `Q` | The returned PID matched the child, the raw wait status was zero, the guard was intact and a new queue opened. |
| `T` | Registration of the 60-second one-shot timer returned zero. |
| `S` | Registration of the SIGTERM watch returned zero. |
| `CLOSED HOLD` | Close returned zero. The saved PIDs, status and guard still matched. |

The trial retained the 11.0.0 scalar launchd changes. A bounded parent called the original imports with the two modeled records. The original service startup path stayed blocked. The queue was closed before the hold, so time spent at the marker cannot demonstrate event delivery. No signal was sent or handler changed by the probe. The separate G4 status report after the trial showed `S1200 STATUS BASELINE` on the FireWire test SSD.

The first G4 check stopped at `s510/child` while still at baseline. A generator change had incorrectly applied the new exit status to the historical helper. Revision 2 restored exit 46 for that reference and retained exit 0 for the new helper. The revised kit passed 190 offline tests. The [public simulation](diagnostics/boot1200.py) and [25 tests](diagnostics/test_boot1200.py) use synthetic data and intercepted calls.

## 11.7.5 QueuePair

On the G4 a private queue opened as descriptor 3. Both registrations returned zero. After close the descriptor was unavailable and Python reported the same SIGTERM handler. The G4 verified the recovery copy twice, matched all 256 modeled shell exits and five queue paths, and reported `S1175 END`. No signal was sent and the test did not wait for timer delivery.

## 11.5.0 QueueMap

**The G4 decoded the first two event registrations in the original launchctl clean-exit path.** The read-only review matched the reconstructed 11.0.0 parent and all 256 modeled exit cases. Both simulated queue descriptors, 3 and 19, produced the same event fields.

| Call site | Modeled request | Failure call site |
| --- | --- | --- |
| `0x8194` | Open a queue with `kqueue` | `0x81c0` |
| `0x820c` | Add a one-shot timer with a 60-second interval | `0x8234` |
| `0x8270` | Register a watch for signal 15, `SIGTERM` | `0x8298` |

Each failure case reached a call to the local routine at `0x6490`. When both simulated registrations succeeded, the model stopped before `_signal` at `0x82a4`. The later `_sysctl` and network calls appear in the instruction listing only. The review did not open a queue, send a signal or start services. The layouts agree with Apple's [launchctl source](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchctl.c#L1387-L1410) and [event definitions](https://github.com/apple-oss-distributions/xnu/blob/xnu-1228.15.4/bsd/sys/event.h).

The G4 verified the recovery copy twice and reached `S1150 END`. The package passed 175 offline checks. The public [queue model](diagnostics/queue1150.py) and [25 tests](diagnostics/test_queue1150.py) exercise synthetic inputs without registering events.

## 11.2.5 ReturnMap

The G4 completed the read-only comparison with `S1125 END`. Of 256 normal exit codes, only 0 reached the original queue call at `0x8194`. Codes 1 through 255, including 46 and 47, returned to the fork site at `0x8094`. The 11.0.0 diagnostic instead loops at `0x811c` after the final console write. Its reconstructed launchctl SHA-256 was `253eb5205965033fd1dc2af196d2a2994adbc5d936632680e9d270a0f13c42f0`. The package passed 150 offline checks.

## 11.0.0 ScalarBoot

**The iBook operator reported `K12345 HOLD` after logout.** This is the first reported completion of all five sleep checks on the modified launchd startup path. In [10.0.0](#1000-bootreturn) the recording ended in a restart after the wait PID appeared.

| Output | What launchctl at PID 2 checked |
| --- | --- |
| `K` | The wait result matched the expected child PID, the raw status was `0x2e00` (exit 46) and the stack guard matched. |
| `12345` | Each request for a one-second sleep returned zero and the counter matched its saved copy. |
| `HOLD` | The PID, status and guard matched again. This is the final message before the deliberate hold loop. |

The operator observed the iBook at the marker for **at least 30 seconds** and then powered it off manually. The numeric PID was not reported. A separate read-only G4 status check on the FireWire test volume returned `S1100 STATUS BASELINE`, verifying the supervisor and cleared trial paths.

The 11.0.0 trial changed both scalar clears, removed the VRSAVE setup and restore, and added progress writes. The outcome cannot identify which change mattered or which instruction executed in earlier trials. Normal service startup remains untested.

The private package passed 140 offline tests. The public [parent model](diagnostics/boot1100.py) and [25 tests](diagnostics/test_boot1100.py) exercise the trace with synthetic inputs, including failed waits, interrupted sleeps, damaged guard values and short writes.

## 10.7.5 ScalarCheck

The G4 completed 40 paired comparisons in memory. Both scalar loops matched the original clears on 20 inputs each, including the 72-byte region, distinct status values, untouched surrounding bytes, general registers, count register and join at `0xcc34`. The G4 also found the VRSAVE read and write before the branch at `0xca10` and the restore at `0xcee0`. This read-only check retained all three accesses. It ended with `S1075 END` after verifying the recovery copy twice. The package passed 125 offline tests.

## 10.5.0 WaitPaths

**The G4 identified two separate ways into vector code in PID 1.** The restored FireWire volume and recovery copy passed the read-only checks. The analysis used the same reconstructed launchd image as 9.5.0 and reproduced the 10.0.0 launchctl digest.

| Condition modeled in launchd | Local route |
| --- | --- |
| The flag tested at `0xca0c` is set | The branch at `0xca10` falls through to the first clear at `0xca18`, skipping `wait4`. |
| `wait4` returns −1 | After two calls assumed to return, the error path reaches the second clear at `0xcc00`. |
| `wait4` returns 0, 1, 3 or 42 | The branch at `0xcbc4` jumps to `0xcc34`, past both clears. |

Each clear uses `vxor` and four `stvx` stores. With a 16-byte-aligned stack the vector stores cover 64 bytes starting at SP+80. Two scalar stores finish the 72-byte region. The paths write different status values at SP+56, zero and 11 respectively. Three VRSAVE accesses at `0xc8e8`, `0xc8f4` and `0xcee0` warrant a separate review.

This pattern fits the anonymous-job and failed-wait cases in Apple's [job_reap](https://github.com/apple-oss-distributions/launchd/blob/launchd-258.25/launchd/src/launchd_core_logic.c#L2165-L2197). The source is a comparison. The actual iBook path, signal and reboot caller remain unknown. The PID 3 printed by launchctl in 10.0.0 belongs to a different wait in PID 2.

The private package passed 100 offline checks, including 25 new [synthetic tests](diagnostics/test_event1050.py) for the [branch model](diagnostics/event1050.py). The G4 finished with `S1050 END`. Neither G4 review installed a startup image.

## 10.2.5 EventMap

The read-only G4 scan covered 25,715 PPC32 words. It found two opcode-4 candidates and eight vector stores in launchd. A possible 16-step path connected the return from `wait4` at `0xcbc0` to `0xcc00`. The scan also found a possible route from the handler candidate at `0x7068` to the reboot call at `0x7184`. The event search reached its limit on some paths and left indirect targets unresolved.

The reconstructed 10.0.0 launchctl trace had no vector matches in its instruction portion. Missing crash metadata on read-only root cannot rule out a fault. The package passed 75 offline tests and the G4 reached `S1025 END`.

## 10.0.0 BootReturn

**The startup parent collected PID 3 and reported it over a freshly opened console. The hold remains unconfirmed.** The iBook recording shows all five bootstrap arguments matched. The helper and shell reported PID 3 under PID 2 with terminal flags 111. The shell accepted `ok` and logged out.

| Time from start of recording | Visible evidence |
| --- | --- |
| 0.00 s | The first frame already shows logout and `S1002 got 0x00000003`. |
| 2.80 s | Disk syncing and process termination first appear. |
| 3.43 s | The console displays `continuing`. |
| 3.47 s | The console displays `done` and `MACH Reboot`. |
| 3.53 s | The display goes dark. |

The interval from logout to shutdown cannot be timed exactly from this clip. S1002 prints the saved wait return **before** the status and guard checks. Neither S1003 nor an explicit STOP appears. The video does not prove exit 46, a sleep count, a signal or which process requested the reboot. A subsequent G4 status check of the FireWire test volume reported `S1000 STATUS BASELINE`.

The private package passed 115 offline tests. The [public parent model](diagnostics/boot1000.py) and [19 tests](diagnostics/test_boot1000.py) reproduce the same first marker under different exit statuses and sleep outcomes.

## 9.7.5 FreshConsole

The supervised iBook test passed 14/14. PID 12 under parent 11 accepted `ok`. After collecting the child, the parent closed just its own stdout, verified EBADF and reopened the console. S972 reported the matching PID `0x0000000c`, S973 confirmed three sleeps, and the parent returned 97. The outer terminal and read-only mounts verified. The shell prompt returned without an intermediate photo pause. The private suite passed 428 offline tests.

## 9.5.0 PathCheck

**The G4 matched both 9.0.0 preflight hashes and verified the recovery copy twice.** It reconstructed the two images in memory from the restored FireWire disk. The results describe possible execution paths. The iBook has not repeated the boot trial.

- **Console.** The zero return from fork reaches `0x8128`. Every route to `execl` in the bounded caller graph includes `revoke("/dev/console")` at `0x8134`, `open("/dev/console", 2)` at `0x8140` and `login_tty` at `0x8db4`. The exec arguments point to `/s400/h` and `-sh`. The graph cannot show whether the calls succeeded.
- **Missing output.** The 9.0.0 parent used inherited stdout for both S902 and its error message. If that descriptor stopped working, both could disappear. A failed S902 write skips the three counted sleeps. The separate hold loop at `0x811c` calls sleep(1) and branches back if it returns.
- **Restart.** The SIGILL setup at `0x7abc` yielded a candidate handler at `0x7068`. A route through `vfork`, `sync`, `sleep(3)` and `reboot(0)` exists in the model. The handler addresses for FPE, BUS and SEGV remain unresolved. The local search found no route from the other three-second sleep at `0x74a8` to that same reboot call.

Neither the signal nor the reboot caller has been observed. The 9.0.0 wait result remains unknown. The [offline analysis](diagnostics/path950.py) has [35 synthetic tests](diagnostics/test_path950.py) drawn from the 50 private package checks.

## 9.2.5 ConsoleMap

The restored G4 setup verified the recovery copy and located one adjacent sequence of `sync` at `0x7174`, `sleep(3)` at `0x717c` and `reboot(0)` at `0x7184`. Two other reboot calls appeared at `0x12f8c` and `0x130a4`. The launchctl scan also located the console calls investigated in 9.5.0. The private suite passed 25 offline tests.

## 9.0.0 BootTrace

**The single-user keyboard check worked. The post-logout hold failed.** The G4 preflight verified the recovery copy twice, reviewed 328 references and located the 524-byte parent trace at `0x1740`. It reported BASELINE before arming. That check describes the disk before the boot attempt.

On the 800 MHz iBook G3, the startup handoff matched all five arguments. S901 reported fork PID 3. The root was read-only. The helper and Bash both reported PID 3, with parent 2 and terminal flags 111. The shell accepted `ok`, printed its own confirmation and logged out.

| Approximate time in the recording | Visible event |
| --- | --- |
| 0.20 s | Shell confirmation and logout |
| 3.20 s | Disk syncing and process termination |
| 3.83 s | Continuing |
| 3.90 s | MACH Reboot |

The shell message mentions S902 and S903 as instructions. Neither the separate `S902 rc46` nor `S903 sleep 3/3` line appeared. The video confirms a reboot sequence. It cannot establish whether the wait returned, which status it collected, whether the parent could still print, or who requested the reboot. The three-second interval alone cannot confirm three sleeps.

The private package passed 107 offline tests. After the attempt, a separate G4 status check on the FireWire test disk returned `S900 STATUS BASELINE`. The supervisor and trial paths verified. This check does not establish filesystem health or how the supervisor was restored.

## 8.7.5 WaitTrace

**14/14 matched under the restored supervisor.** Parent 11 reported child 12 before the prompt and again after logout with exit 46. All three sleeps and the guard check passed. The parent returned 87. The read-only mounts, restart and EOF controls matched and `SaharaG3#` returned. The private suite passed 402 offline tests.

## 8.5.0 TwoKeys

**14/14 matched on the 800 MHz iBook G3.** The fixed-child control returned 60. Under the restored supervisor, parent 11 started shell 12 with terminal flags 111. It accepted `ok` and logged out. S847 confirmed the PID, exit 46 and three completed sleeps. The second interactive login reported PID 13, parent 11 and terminal flags 111. It accepted `go` and logged out. S848 confirmed exit 47. The parent returned 85.

Terminal flags and read-only mounts matched after the relay. Restart control PID 17 returned 47 and natural EOF control PID 18 returned 0. Both 9L31b probes returned 41 with matching markers and paths. The output fit on one screen through `SaharaG3#`. Code-signing and job-control warnings remained visible. Both replies were fixed strings. The startup parent’s behavior after logout remains open.

The private suite passed 377 offline tests. The [public model](diagnostics/loop700.py) now covers both login variants with 105 [instruction tests](diagnostics/test_loop700.py) across the series. These simulate the parent with supplied call results. The keyboard evidence comes from the iBook.

## 8.2.5 SecondLogin

**14/14 matched on the same iBook.** After keyboard shell 12 logged out with exit 46 and three sleeps completed, interactive login shell 13 ran a fixed command without a second keyboard reply. Both reported parent 11 and terminal flags 111. S823 confirmed exit 47. The parent returned 82, the read-only checks passed and the supervisor prompt returned.

## 8.0.0 SecondShell

**14 of 14 checks matched on the 800 MHz iBook G3.** Under the restored Sahara supervisor, the separate fixed-child control returned 60. The keyboard shell reported PID 12, parent 11 and terminal flags 111. It accepted `ok` and logged out. S797 confirmed the wait PID, exit 46 and three successful sleeps. A second Bash process then reported PID 13, parent 11 and terminal flags 111. It ran a fixed noninteractive command without another keystroke. S798 confirmed exit 47 and the parent returned 80.

The original terminal and read-only mounts matched after both processes. The separate restart control at PID 17 returned 47. The EOF control at PID 18 returned 0. Both 9L31b probes returned 41 with matching markers and paths. The whole run and the returned `SaharaG3#` prompt fit on one screen. Code-signing warnings were visible and the interactive shell still lacked job control.

The private suite passed 327 offline tests. The [public PowerPC model](diagnostics/loop700.py) and [instruction tests](diagnostics/test_loop700.py) cover the two executable paths and wait results. The supervised pass leaves the unexpected 5.0.0 startup restart unexplained.

## 7.7.5 AfterLogout

**14 of 14 checks matched on the same iBook.** The keyboard child ran first. PID 12 under parent 11 accepted `ok` and logged out. S772 confirmed exit 46 and three completed sleeps. The same parent then forked a distinct child that immediately exited 47. S773 confirmed the fresh PID, exit status and guard. The parent returned 77. The read-only mounts, restart 47, EOF 0 and both 9L31b checks matched. The prompt returned without a photo pause. The private suite passed 302 offline tests.

## 7.5.0 TwinWait

**14 of 14 checks matched on the 800 MHz iBook G3.** After the separate fixed-child control returned 60, S746 started the two-child test. The keyboard shell reported PID 13 under parent 11, terminal flags 111 and stderr PID 13. It accepted `ok` and logged out. S747 confirmed two distinct child PIDs and exits 47 and 46. S748 confirmed three sleeps and an intact guard. The keyboard parent returned 75.

The parent now saves the keyboard wait result at SP+84 via `0x8118` before loading the sleep argument at `0x811c`. After the hold, it checks that result against the keyboard fork PID and verifies both copies of the first PID. The [offline tests](diagnostics/test_loop700.py) include a stale first PID paired with the correct second status. The [model](diagnostics/loop700.py) reproduces the difference between 7.2.5 and 7.5.0 in that case.

The parent regained terminal flags 111 and the mounts stayed read-only. The restart control at PID 17 returned 47 and the EOF control at PID 18 returned 0. Both 9L31b probes returned 41 with matching markers and paths. The run and returned `SaharaG3#` prompt fit on one screen. Code-signing warnings remained visible and the shell still lacked job control. The private suite passed 277 offline tests. The 5.0.0 startup restart remains unresolved.

## 7.2.5 WarmWait

**14 of 14 checks matched on the same iBook.** One supervised parent used the fork and wait stubs twice. The first child's PID and exit 47 matched. Shell PID 13 under parent 11 accepted `ok` with terminal flags 111. S722 confirmed the first wait PID and both statuses, including keyboard exit 46 at SP+56. Loading the sleep argument overwrote the second wait PID. S723 confirmed three sleeps and the guard. The parent returned 72. The read-only mounts, restart 47, EOF 0 and both 9L31b probes matched. The prompt returned without a photo pause. The private suite passed 252 offline tests.

## 7.0.0 LoopReturn

**14 of 14 checks matched on the 800 MHz iBook G3.** The shell ran at PID 2 under the Sahara supervisor. The plain-shell rejection returned 64 and the fixed-child control returned 60. At S696 the keyboard shell reported PID 12, parent 11 and terminal flags 111. It accepted `ok` and logged out. S697 confirmed exit 46 at SP+56. S698 confirmed three completed sleeps and an intact guard. The keyboard parent returned 70.

The test retained the wait branch to `0x811c` and restored the backward branch from `0x8124` to `0x811c`. A checked counter allowed two trips back. The sleep call moved to `0x80b8` so the third return could leave the loop. Loading the sleep argument overwrites the keyboard wait PID in both 6.7.5 and 7.0.0. The keyboard PID check inside the shell and the saved exit status remain separate evidence.

The parent terminal and read-only mounts matched. The restart control at PID 16 returned 47 and the EOF control at PID 17 returned 0. Both 9L31b checks returned 41 with matching markers and paths. The prompt returned on one screen. Code-signing warnings were visible and job control remained unavailable. The 5.0.0 startup restart remains unexplained.

The private suite passed 227 offline tests. The [public model](diagnostics/loop700.py) reproduces both parent routines. Its [19 tests](diagnostics/test_loop700.py) check the loop, failure exits and simulated child handoff.

## 6.7.5 BranchHold

**14 of 14 checks matched on the same iBook.** The fixed-child parent returned 60. The supervised keyboard path branched straight from the wait continuation at `0x80b4` to `0x811c`. Shell PID 12 under parent 11 accepted `ok` with terminal flags 111. S672 confirmed exit 46 at SP+56 and S673 confirmed three sleeps with the guard intact. The parent returned 67. The read-only mounts, restart 47, EOF 0 and both 9L31b checks passed. The prompt returned without a photo pause.

## 6.5.0 DirectHold

**14 of 14 checks matched on the 800 MHz iBook G3.** The fixed-child control returned 60. At S646 the keyboard parent forked shell PID 12 under parent 11. The shell reported terminal flags 111, accepted `ok` and logged out. The parent saved the wait result and entered the sleep loop without printing or checking the result first. S647 confirmed the matching child PID and exit 46 at SP+56 after the hold. S648 confirmed three successful sleeps and an intact guard. The parent returned 65.

The terminal and read-only mounts matched after the relay. The next child returned 47 and the EOF control returned 0. Both build checks found 9L31b with status 41. The final photograph shows the whole test and the returned `SaharaG3#` prompt with no photo pause. Job control remained unavailable. Mount and diagnostic code-signing warnings were visible.

The supervised branch at `0x80b4` lands at `0x8118` to save the wait PID before `0x811c` loads the sleep argument. The [5.0.0 trial](#500-bootconsole) jumped directly to `0x811c`. The original restart remains unexplained. No startup files changed.

The private package passed 177 offline tests. The [public generator](diagnostics/hold650.py) reproduces both supervised keyboard parent routines. Its [15 tests](diagnostics/test_hold650.py) simulate external calls and include the difference in when a wait mismatch is detected.

## 6.2.5 LazyKeyboard

**14 of 14 checks matched.** The keyboard relay ran under the parent using the existing fork, wait and sleep stubs. It checked shell PID 12 under parent 11 and exit 46 before the three sleeps. S623 confirmed the saved state and the parent returned 62. Both restart and EOF checks passed. The read-only root and the returned prompt were visible. The forced photo stop proved unnecessary, so 6.5.0 pauses only when the next output would exceed 46 lines.

## 6.0.0 LazyWait

**16 of 16 checks matched on the 800 MHz iBook G3.** The recording shows S595 before fork, S596 after the parent collected the matching PID and exit 46, and S597 after all three sleeps returned zero with saved state intact. The parent returned 60. The diagnostic used the existing fork, waitpid and sleep stubs in a private copy of launchctl with a custom entry point. The recording cannot establish exactly when dyld bound those symbols.

The separate 5.9.0 control accepted `ok` in shell PID 32 under parent 31. S586 followed logout. S567 through S569 verified the PID, exit 46 at SP+56, three successful sleeps and the saved state. The parent returned 59. Terminal flags were 111 and the mounts stayed read-only. The fresh child returned 47 and natural EOF returned 0. The build check found 9L31b, status 41, marker and paths. The screen returned to `SaharaG3#`. Job control remained unavailable and mount code-signing warnings were visible. The [startup restart](#500-bootconsole) remains unexplained.

The private package passed 127 offline tests. The [public routine](diagnostics/lazy600.py) emits the same 663 bytes of project code and messages. Its [eight offline tests](diagnostics/test_lazy600.py) model library and system calls. They require no Apple binaries.

## 5.9.0 LinkedWait

**13 of 13 matched.** S585 and S586 bracketed the keyboard child and wait. Linked calls through local stubs returned to the expected instructions. The parent verified the PID, status and guard after three sleeps and returned 59. Both restart and EOF controls passed and the prompt returned.

## 5.8.0 BoundaryWait

**13 of 13 matched.** S575 and S576 marked the fork and the verified wait before the sleep loop. The keyboard child returned 46, the three sleeps returned zero and the parent returned 58. The read-only mount and build checks passed.

## 5.7.0 TraceWait

**11 of 11 matched.** With loader tracing enabled, shell PID 10 under parent 9 accepted `ok`. S569 reported static import flags of `ctl=111 key=000` for fork, wait and sleep. The parent returned 57 with saved state intact. The prompt returned after both controls.

## 5.6.0 LoopWait

**14 of 14 checks matched on the second run.** The first attempt printed `STOP keyboard`. The parent reported status 89 at S557 because the child did not return the required exit 46. That attempt stopped before the sleep loop. The screen does not establish why the keyboard check failed.

On retry the shell at PID 22 accepted `ok`. Parent 21 collected the matching PID and exit 46 using the status slot at SP+56. All three calls to `sleep(1)` from the same instruction returned zero. The saved PID, status and adjacent guard were intact. The parent returned 56, the read-only mounts matched and the Sahara prompt returned. The original [5.0.0 restart](#500-bootconsole) remains unexplained.

## 5.5.0 KeyWait

**14 of 14 checks matched.** The native parent at PID 11 waited for the keyboard shell at PID 12 to exit with 46. It then called `sleep(1)` at two separate locations. Both calls returned zero and the parent returned 55. The iBook returned to the supervisor's prompt with the root still read-only.

## 5.4.0 WaitSleep

**14 of 14 checks matched.** One native PowerPC parent collected the expected child PID and exit 46, completed two one-second sleeps and returned 54. The run took about two seconds for that helper. The keyboard test ran separately. The read-only root and both build controls matched.

## 5.3.0 SleepCheck

**14 of 14 checks matched on the 800 MHz iBook G3.** The keyboard helper and login shell both reported PID 9. After logout, Bash at PID 2 received status 46. A separate PowerPC child verified the sleep import, called `sleep(1)` twice and exited with the expected status 53. Both calls returned zero. The elapsed time was about two seconds including loading.

The parent verified the console and read-only mounts. Both build controls matched `9L31b` and the Sahara prompt returned. This helper resolved its sleep import at load time. The [5.0.0 restart](#500-bootconsole) remains unexplained. We have no live trace of the startup parent after logout.

## 5.2.0 WaitRoute

**14 of 14 checks matched.** The G4 checked the historical trial digest and modeled the instructions following the wait call. The G3 supplied three observed child statuses under the restored supervisor.

| Child outcome | Status | Original target in model | Trial target in model |
| --- | --- | --- | --- |
| Keyboard input | 46 | `0x8094` | `0x811c` |
| File input | 47 | `0x8094` | `0x811c` |
| End of input | 0 | `0x8194` | `0x811c` |

The trial branches to the same sleep loop whenever the wait call returns. The table gives predicted destinations. It cannot establish that the trial reached them.

## 5.1.0 ConsoleWait

**14 of 14 checks matched.** With the Sahara supervisor restored, the login shell at PID 16 accepted `ok`. Bash at PID 2 received status 46, resumed and started a new child that returned 47. End of input returned zero and another child returned 47. The root stayed read-only.

## 5.0.0 BootConsole

**The 800 MHz iBook G3 accepted keyboard input in Bash during single-user startup.** The G4 verified the four startup images from [4.0.0](#400-boothandoff). Only the fifth image changed. It now hands control to a login shell for one fixed input check.

- The launcher matched all five arguments. The single-user banner reported a read-only root and no filesystem check.
- The PowerPC helper and Bash both printed `00000003`. Bash reported PID 3, parent PID 2 and terminal flags `111` for standard input, output and error. The standard error line also reported PID 3.
- The shell read `ok` as data, confirmed the keyboard and PID match, then printed `logout`.

The tester reported an **unexpected automatic restart** and captured the photo on the second attempt. The keyboard check passed. The expected hold after logout remains unverified. The photo ends at `logout` and shows neither the parent’s wait result nor the cause of the restart. General command entry, job control, normal service startup and a desktop remain unverified. The post-trial G4 status check returned `S500 STATUS BASELINE`, confirming that the Sahara supervisor was active and the trial paths were clear. This check covers the startup files only.

## 4.9.0 AutoReturn

**14 of 14 matched under the Sahara supervisor.** With only standard error connected to the terminal, the shell reported `001` and returned 47. The keyboard case reported `111` and returned 46. A child reached end of input and returned zero. A fresh child then returned 47.

## 4.8.0 AutoConsole

**14 of 14 matched under the Sahara supervisor.** Bash detected the keyboard console without a forced interactive flag. The helper and shell agreed on PID 30. The keyboard check returned 46, the noninteractive file check returned 47 and empty input returned zero.

## 4.7.0 PIDCheck

**14 of 14 matched under the Sahara supervisor.** The shell rejected a missing PID with status 97 and an incorrect PID with 98. On the keyboard path, Bash verified the helper’s PID 40 and returned 46. The parent verified the console and read-only mounts after the handoff.

## 4.6.0 DirectConsole

**14 of 14 matched on the iBook G3.** DirectConsole ran the keyboard shell in the foreground without capturing its output. The test shell closed descriptors 3 and 4 in each direct child. S457 compared the captured file case automatically. For S458 the console photo showed both the helper and Bash printing `0000002d`, matching decimal PID 45 on stdout and stderr.

| Check | Input | Child PID | Parent PID | Terminal flags for stdin, stdout, stderr | Expected and observed status |
| --- | --- | ---: | ---: | --- | ---: |
| S457 | File | 41 | 2 | `000` | 45 |
| S458 | Keyboard | 45 | 2 | `111` | 46 |

Typing `ok` returned control to PID 2. S459 verified terminal flags `111` and unchanged read-only mounts. Both build checks returned 41 on `9L31b`. Job control remained unavailable. The restored supervisor stayed at PID 1. This test did not start services.

The three private test packages passed 66 offline tests in total. These used temporary files, simulated loader records, host Bash and a PowerPC instruction model. The table records the separate iBook run.

## 4.5.0 ConsoleIO

**14 of 14 matched.** ConsoleIO stopped before shell launch when its report descriptor was closed. With descriptor 3 available, file input reported PID 42 and terminal flags `010`. Keyboard input reported PID 46 and `111`. Both output streams showed PID 46 and the parent received zero. Mounts stayed read-only.

## 4.4.0 RelayReturn

**14 of 14 matched.** RelayReturn preserved PID 34 across the keyboard handoff and returned zero. PID 38 returned the intended 41. PID 42 reached file EOF and returned zero. A fresh launch used PID 46 and also returned zero. All four children reported parent PID 2. Read-only mounts were unchanged.

## 4.3.0 NativeRelay

**14 of 14 matched on the iBook G3.** The [PowerPC helper](diagnostics/s430/) required the single login argument observed during the 4.0.0 handoff. S427 rejected `sh` without the dash. S428 and S429 accepted `-sh`, recorded the helper PID and compared it with the PID reported by Bash after exec.

| Input | PID before and after exec | Parent PID | Wait status |
| --- | ---: | ---: | ---: |
| File | 41 | 2 | 0 |
| Keyboard | 45 | 2 | 0 |

Typing `ok` produced a logout and returned control to PID 2. The mount list stayed unchanged with root read-only. Both build checks returned 41 on `9L31b`, and the Sahara prompt returned. The console reported job control unavailable. The restored supervisor remained PID 1 throughout. An interactive session from the 4.0.0 startup path remains untested.

The three packages in this update passed 40 offline tests in total. Those tests use temporary files, simulated loader records, Bash and a PowerPC instruction model. The table records the separate iBook run.

## 4.2.0 ShellReturn

**14 of 14 matched.** [ShellReturn](diagnostics/s420/) received zero from keyboard PID 24. PID 2 started a new child that returned 41. The next shell reached file EOF and returned zero. Its successor also returned zero. Read-only mounts were unchanged.

## 4.1.0 ConsoleShell

**14 of 14 matched.** [ConsoleShell](diagnostics/s410/) launched interactive Bash login shells under PID 2. File input used PID 22 and keyboard input used PID 23. Both returned the expected 41. The parent resumed and verified the read-only mounts.

## 4.0.0 BootHandoff

**The iBook G3 reached the login shell handoff during a single-user boot.** The [startup trial](diagnostics/s400/) used a modified PPC32 copy of Apple’s `launchd` as PID 1. The G4 verified the 3.9.0 recovery files and built the trial copies locally. The G3 photo records the following sequence.

- C and D reported parent PID 1 and matched all five arguments, `/sbin/lctl.400 bootstrap -S System -s`.
- The loader reported `/s400/launchctl` and the console printed the single-user banner. The root device was read-only and fsck had not run.
- E and F showed that the diagnostic at `/s400/h` received exactly one argument, `-sh`. It entered the planned HOLD.

The G4 then reported RESTORED. A separate status check returned BASELINE. This verifies the supervisor and trial path checks. The handoff stopped before an interactive shell, shell exit, normal System service startup or a desktop. The [trial instructions](diagnostics/s400/01-TRIAL-AND-RESTORE.txt) cover manual recovery. The published files contain source and tests. Generated system images and recovery files stay private.

The four stages in this update passed 645 offline tests, including 47 for the startup experiment. These cover modeled PowerPC instructions, branch targets, argument matching and recovery from interrupted switches on temporary files.

## 3.9.0 RecoveryCheck

**14 of 14 matched on the iBook.** [RecoveryCheck](diagnostics/s390/) checked the supervisor, saved original and separate recovery file. Five trial paths were clear. Two children returned 1 then 0 and the parent resumed. Both build controls returned 41 on `9L31b`.

## 3.8.0 CallFrame

**14 of 14 matched on the iBook.** [CallFrame](diagnostics/s380/) measured a 2,272-byte frame with a shadow slot at 2,200. The rounded stores, tail, guards and r28 passed. The return restored the link register, r15 through r31, shadow value and stack pointer. This child modeled the register save slot in ordinary memory.

## 3.7.0 ScalarLane

**14 of 14 matched on the iBook.** [ScalarLane](diagnostics/s370/) exercised integer operations and the scalar stores together. With a stack pointer remainder of 12 modulo 16, bytes 52–67 and 80–83 were cleared with the 12-byte gap intact. Register, condition and stack checks passed. This measured the standalone child’s alignment.

## 3.6.0 FramePair

**The iBook G3 passed 14 of 14 checks in short mode.** The [FramePair child](diagnostics/s360/) and the previous child both reported an entry stack pointer with remainder 12 modulo 16. S357 cleared bytes 64–79 and 80–83 relative to its frame. S358 rounded the first address down and cleared bytes 52–67 and 80–83. The 12 bytes at 68–79 kept their original values. S359 reversed the write order and verified the guards and stack restoration.

Both build controls returned 41 with the expected marker and paths on build `9L31b`. The root stayed read-only and the Sahara prompt returned. The 47-check full run was exercised in offline simulation only. The four diagnostic suites added here passed 716 offline tests. Neither child measures the stack at the live vector instruction.

## 3.5.1 EntryStack

**14 of 14 matched.** [EntryStack](diagnostics/s351/) reported an entry remainder of 12. That value would trip the earlier alignment check. The separate word at offset 80, the aligned window and the rounded scalar stores at all 16 offsets passed with guards intact.

## 3.5.0 ScalarProbe

**Stopped with stack child status 47.** The [first native probe](diagnostics/s350/) stopped after S339. The console returned to the Sahara prompt without a final control. Status 47 alone did not identify the failing check. The subsequent probe measured its own stack separately.

## 3.4.0 StackWindow

**14 of 14 matched.** [StackWindow](diagnostics/s340/) modeled the 2,272-byte frame and the saved VRSAVE slot at offset 2,200. The aligned window cleared bytes 64–83. All 15 misaligned cases were detected. This stage also introduced the shorter hardware run with opening and closing controls.

## 3.3.0 ScalarCheck

**38 of 38 checks matched on the 800 MHz iBook G3.** The [three new checks](diagnostics/s330/) used Bash strings representing 64 bytes. For each offset from 16 through 47 the model rounded the address down to the start of a 16-byte block and cleared four words. The result matched the G4 reference, including the unchanged bytes on either side. Clearing adjacent blocks at offsets 31 and 32 also matched in both orders.

The G4 analysis reported `straight=Y` and `integer-gap=Y` between `vxor` at `0x3eb8` and `stvx` at `0x3ed4`. The traced graph showed only sequential edges within this interval. Indirect entries can escape the model. The G3 did not execute a native substitute or start a System session.

## 3.2.0 ShellParent

**35 of 35 matched.** Each [pair of children](diagnostics/s320/) had distinct PIDs and the same parent. The collector resumed after waits of 1 then 0 and 41 then 0. It stopped at the two-child limit after 1 then 41.

Every plain return in the G4 caller model from `0x3e98` required both vector sites. The graph assumes calls return and can include untaken branches.

## 3.1.0 ShellGate

**32 of 32 matched.** The [gate tests](diagnostics/s310/) ran the build control after an immediate zero or a retry that returned zero. Two consecutive usage errors skipped the control. Across all three milestones, both outer controls matched build `9L31b` and returned status 41. The root stayed read-only and the Sahara prompt returned.

## 3.0.0 ShellRelay

**29 of 29 checks matched on the 800 MHz iBook G3.** The [relay probes](diagnostics/s300/) combined the previous input, environment and process checks. Each child restored its input pipe and replaced itself with Bash running as `-sh`. The replacement verified the original PID, working directory, file creation mask and exported input before running a helper.

| Probe | Replacement shell | PID / parent | Wait status |
| --- | --- | --- | --- |
| S297 | Read the system build | 136 / 134 | 41 |
| S298 | Request bootstrap usage without a session | 142 / 140 | 1 |
| S299 | Handle usage status 1 and then run help | 148 / 146 | 0 |

The parent collected all three expected statuses. Both build controls matched `9L31b`. The root was read-only and the Sahara prompt returned.

The G4 reported `chain=Y`. Within its caller graph, the sequence from `0x8dd8` through `0x8e90` had one entry and resolved the arguments for `execl("/bin/sh", "-sh", NULL)`. This static analysis assumes library calls return normally. The G3 probes used the working Bash image under the supervisor. Running stock `/bin/sh` and starting a System session remain open questions.

## 2.90 ShellPath

**26 of 26 matched.** The [G3 checks](diagnostics/s290/) verified the login shell name and argument count, consumption of one line before replacement, and restoration of the input pipe after redirection. The G4 model tracked register 28 across recognized calls and resolved the executable argument to `/bin/sh` on one path.

## 2.80 CloneCheck

**23 of 23 matched.** On the restored test SSD, [three child probes](diagnostics/s280/) verified the exported PID, working directory and file creation mask after replacement. Each returned zero. The preflight verified project files and the prior map. Its scope excludes disk health and whole-disk integrity.

## 2.70 ShellInput

**20 of 20 matched.** The [replacement shells](diagnostics/s270/) read commands from a pipe. The build control, missing-session usage and help returned 41, 1 and 0. The G4 identified `execl` and the login argument. The executable path was still unresolved at this checkpoint.

## 2.60 ShellHandoff

**iBook G3 · 17 of 17 checks matched.** The [handoff test](diagnostics/s260/) replaced a child shell with a second Bash image in three cases. The shell and parent IDs matched across each replacement, and the loader checks passed for both images.

| Check | Second shell | PID / parent | Wait status |
| --- | --- | --- | --- |
| S257 | Explicit exit | 20 / 18 | 17 |
| S258 | Missing-session usage | 24 / 22 | 1 |
| S259 | Help | 29 / 27 | 0 |

The G4 summary displayed on the iBook identified one direct exec call at `0x8e90`. The model found caller paths to that site and to the zero-exit call without recognized vector instructions. Every modeled caller path from `0x3e98` to `0x3ed4` passed through `0x3eb8`. The model assumes calls return. Actual branch decisions remain unknown.

Both build controls returned 41 and matched `9L31b`. The Sahara prompt returned with the supervisor still at PID 1. This run did not request a System session. The package passed 125 offline tests.

## 2.50 ShellBridge

**iBook G3 · 14 of 14 checks matched.** In [ShellBridge](diagnostics/s250/), the parent collected 17, 255 and 41 from the first child in three separate cases. In each case a fresh child ran help and returned 0. The earlier retry checks and both build controls passed. The package passed 117 offline tests.

## 2.40 PhotoWait

**iBook G3 · 11 of 11 checks matched.** The [photo pause](diagnostics/s240/) kept the first page visible until Return. Help succeeded with one child and skipped the retry. A usage error followed by help recovered with two children. Two usage errors reached the retry limit. The second page showed the final control and the returning shell prompt. The package passed 110 offline tests.

## 2.30 ShellBatch

**iBook G3 · All eight checks matched.** The [cumulative diagnostic](diagnostics/s230/) ran on the 800 MHz iBook with the Sahara supervisor. The first lines scrolled out of the photograph. The final summary and returning prompt are visible.

| Check | Observed result |
| --- | --- |
| A and A2 | Both returned 41 with markers and paths verified. A2 reported build `9L31b` and matched the G4 XML reference. |
| B | Direct `bootstrap -s` printed usage and returned 1 without a session name. |
| C | Shell PID 11 reported 1 at EOF. Parent 9 collected 1. |
| D | PID 14 resumed after status 1, ran help and finished with exit and wait both 0. |
| 2.27 | Help followed by the missing session gave exit and wait 1. |
| 2.28 | The shell handled the expected error and explicitly returned 0. |
| 2.29 | Two consecutive usage and help pairs in PID 31 ended with exit and wait 0. |

[2.22 ShellResume](diagnostics/s222/) passed 84 offline tests. Its recovery case ran on hardware as part of 2.30. Steps 2.23 through 2.26 model part of the PowerPC fork and wait path using supplied call results. The 2.30 package passed 99 offline tests. The separate G4 report has not been reviewed. These probes leave actual System bootstrap untested.

## 2.21 ShellEOF

**iBook G3 · All five checks matched.** The [test](diagnostics/s221/) compared the login shell's exit status with the parent's wait result. Under parent 9, PID 11 returned 1 for missing-session usage and PID 14 returned 0 for help. Both build checks matched `9L31b`. The shell prompt returned.

## 2.20 ShellWait

**iBook G3 · All five checks passed.** The [test](diagnostics/s220/) ran under the Sahara supervisor on a read-only root. Parent PID 9 waited for each child separately. Each child started as Bash with the name `-sh` and replaced itself with the private copy of `launchctl`.

| Check | Observed result |
| --- | --- |
| A and A2 | Both controls returned 41, matched the library paths and reported build `9L31b`. |
| B | Direct `bootstrap -s` printed the missing-session usage and returned 1. |
| C | PID 10, parent 9, printed the same usage. The parent collected 1. |
| D | PID 11, parent 9, printed help. The parent collected 0. |

The prompt returned. The shell tests omitted a session name throughout. They leave the actual System startup path untested.

### From help to shell return

| Version | Result |
| --- | --- |
| [2.19 ShellReturn](diagnostics/s219/) | The child reported 1 for missing-session usage and passed it to the parent. A fresh child returned 0 for help. |
| [2.18 BootstrapUsage](diagnostics/s218/) | Both `bootstrap` and `bootstrap -s` printed the expected usage and returned 1. |
| [2.17 ShellChild](diagnostics/s217/) | Bash as `-sh` returned 17 on request and ran help successfully in a separate probe. |
| [2.16A SystemPath](diagnostics/s216/) | G4 analysis identified the System comparison and the single-user fork and wait path. The revised optional display tolerates the end of the code section where 2.16 stopped. |
| [2.15 BootstrapMap](diagnostics/s215/) | The G4 mapped both vector sites to a routine at `0x3e98`. Whether startup reaches them remains open. |
| [2.14 CtlHelp](diagnostics/s214/) | On the iBook the private helper printed help and returned 0 between matching controls. |
| [2.13 CtlPreflight](diagnostics/s213/) | The G4 found two vector patterns in the modeled bootstrap path and none in the modeled help path. |

## 2.12 PID1Args

**iBook G3 · All five arguments matched.** The [diagnostic child](diagnostics/s212/) reported parent PID 1 and recorded `/sbin/lctl.212 bootstrap -S System -s`. This confirms the four arguments after the executable name predicted by the [2.11 G4 check](diagnostics/s211/). The child held for a photograph. The subsequent G4 [recovery](diagnostics/s212/RECOVERY.txt) and status checks confirmed the supervisor was back in place.

## 2.11 BootstrapArgs

**G4 · Static prediction confirmed on the next boot trial.** The read-only check decoded the argument stores in the original PowerPC caller. The earlier three-word comparison could not match this five-word invocation.

## 2.10 PID1Trial

**iBook G3 · Child reached, argument check mismatched.** The G4 verified the [trial](diagnostics/s210/) on the spare, including the saved supervisor and the original Apple executable. A private PowerPC copy used generic subtype 0 and redirected its one `/bin/launchctl` path to a standalone marker. These edits invalidate the copy’s signature. The stock helpers stayed in place.

| G3 observation | What it establishes |
| --- | --- |
| A and B, then the kernel identified `launchd.s210` as PID 1 | The handoff reached the modified Apple image. |
| The loader listed the private libraries and announced the initializer at `0x103e8` | The image reached the same call seen in 1.70. |
| C reported the launchctl path and parent PID 1 | Apple’s launchd progressed far enough to start the diagnostic child. |
| D reported other arguments, then HOLD | The test expected exactly three words including the program name, with `bootstrap` and `SingleUser` in the last two slots. It did not log the actual count or words. |

The child waited deliberately. No stock bootstrap or shell was tested. The G4 reported `ARMED` on the FireWire spare. During [recovery](diagnostics/s210/RECOVERY.txt) it reported `RESTORED` and verified the original Sahara supervisor. A separate status check returned `S210P STATUS BASELINE`.

## 2.09 StartupPreflight

**G4 · Passed before 2.10.** The [read-only check](diagnostics/s209/) found the restored supervisor, clear trial paths and build `9L31b`. Both stock helpers still had subtype 10. The private library model alone cannot predict a successful boot.

### Local launch data tests

These tests ran under the Sahara supervisor. The sample stayed in memory and no job was submitted.

| Version | iBook result |
| --- | --- |
| [2.01 LaunchArray](diagnostics/s201/) | Empty, single and three-element argument arrays passed. |
| [2.02 LaunchJob](diagnostics/s202/) | The nested arguments survived either insertion order with the label. |
| [2.03 LaunchSettings](diagnostics/s203/) | The 2.04 package records a five-probe pass for the flags and interval. |
| [2.04 LaunchCombined](diagnostics/s204/) | Three, four and five fields passed together. |
| [2.05 LaunchCopy](diagnostics/s205/) | The copied fields survived release of the original. |
| [2.06 LaunchEdit](diagnostics/s206/) | Interval, flag and nested edits passed with the original isolated. |
| [2.07 LaunchWalk](diagnostics/s207/) | All five pairs were visited, including on the surviving copy. |
| [2.08 LaunchRemove](diagnostics/s208/) | Removal left four pairs and restoration returned the field. Both build controls matched. |

## 2.00 LaunchData

**iBook G3 · Passed.** The [three launch data probes](diagnostics/s200/) created and freed an empty dictionary, copied the sample label into a string, then inserted and retrieved it under `Label`. The [wrapper](diagnostics/s200/c.sh) reported five matches. A, B, C, D and A2 each returned 41 with the expected marker and library paths. A and A2 both matched the G4 XML reference for build `9L31b`.

The shell returned at PID 2 under the Sahara supervisor. The root remained read-only. This verifies local data conversion. Apple’s `launchd` did not receive the sample or run as PID 1 during this test.

### From system files to a sample job

| Version | Hardware result |
| --- | --- |
| [1.92 PlistFile](diagnostics/s192/) | The G4 first stopped because the expected spare was absent at its mount path. The 1.93 test notes record a subsequent five-probe iBook pass with build `9L31b`. |
| [1.93 PlistBytes](diagnostics/s193/) | The iBook matched the G4’s file bytes and recovered the same build from the parsed data. |
| [1.94 PlistArgs](diagnostics/s194/) | The two-element root and three UTF-8 strings in `ProgramArguments` matched. |
| [1.95A PlistFields](diagnostics/s195/) | The original G4 builder stopped before installation because Python 2.5 lacks `tuple.index`. The revised builder uses a list. The G3 verified `RunAtLoad=true`, `KeepAlive=false` and `StartInterval=300`. |
| [1.96 PlistWalk](diagnostics/s196/) | The dictionary callback visited three entries. Their keys and values matched. |
| [1.97 PlistJob](diagnostics/s197/) | A two-key job preserved its label and arguments. |
| [1.98 PlistCombined](diagnostics/s198/) | All five fields matched in one dictionary. |
| [1.99 PlistJobRoundTrip](diagnostics/s199/) | Encoding and reparsing the sample as XML preserved all five fields. |

## 1.91 PlistRoundTrip

**iBook G3 · Passed.** The [new probes](diagnostics/s191/) serialized the version dictionary to nonempty XML in memory and parsed it into a dictionary. The build string recovered from that second dictionary was `9L31b`, matching the spare’s XML reference from the G4. All five checks returned 41 with matching markers and paths. The root stayed read-only and the shell returned. The 80 offline tests also passed. No service was started.

## 1.90 ICUBuild

**iBook G3 · Passed.** The original [1.85 probes](diagnostics/s185/) ran with the [1.89 private ICU copy](diagnostics/s189/). The dictionary copy succeeded, the lookup returned a string and the UTF-8 result was `9L31b`. The [wrapper](diagnostics/s190/c.sh) reported `S190 G4 XML matched.` Both key controls and all three dictionary probes returned 41 with the expected markers and paths. The shell stayed at PID 2 under the restored supervisor with a read-only root.

This run verifies the build value for this installation. The iBook did not run the full `launchctl` bootstrap command or repeat the 1.70 boot. The earlier startup failure remains open.

### From library loading to the build string

| Version | Machine | Observation |
| --- | --- | --- |
| [1.81 CtlCopies](diagnostics/s181/) | iBook G3 | All seven checks passed using private library copies. The combined child reached its marker after initialization. |
| [1.82 CtlImports](diagnostics/s182/) | iBook G3 | The three synthetic import tables had 14, 37 and 183 nonzero slots. |
| [1.83 CtlBoolean](diagnostics/s183/) | iBook G3 | Boolean type, object and true value checks passed. |
| [1.84 CtlBuildKey](diagnostics/s184/) | iBook G3 | The key was a string. ASCII and UTF-8 both produced `ProductBuildVersion`. |
| [1.85 CtlBuildValue](diagnostics/s185/) | iBook G3 | B stopped at PC `0x009a3b5c`, LR `0x009a33fc`, status 132 with no marker. Lookup and conversion did not run. |
| [1.86 CtlDictTrace](diagnostics/s186/) | iBook G3 | Dictionary type passed. C stopped after the copy marker at the same PC and LR. The exception subcode was `0x009a3b5c`, status 132. The mapped ICU text started at `0x009a0000`. |
| [1.87 ICUFault](diagnostics/s187/) | G4 | The saved ICU offset was `+0x3b5c`, near the start of ICU’s Locale initialization routine. |
| [1.88 ICULocale](diagnostics/s188/) | G4 | Static inspection identified a VRSAVE read at that offset and vector operations in the same routine. |
| [1.89 ICUScalar](diagnostics/s189/) | iBook G3 | A private copy with six instruction changes let the original 1.86 child complete the copy, type, object and release steps. All four checks passed. Other ICU paths remain untested. |

## 1.80 CtlLibraries

**iBook G3 · Controls matched.** Both baseline children returned 41. The individual [library tests](diagnostics/s180/) returned 133 and named IOKit, CoreFoundation, libedit and Security respectively. The combined test named IOKit first. The shell returned. These errors established the baseline for 1.81.

### Startup dependencies and child controls

| Version | Finding |
| --- | --- |
| [1.71](diagnostics/s171/) and [1.72](diagnostics/s172/) | The G4 found subtype 10 for the original launchd, launchctl and sh, and subtype 0 for Bash. It counted 212 launchd imports and 183 launchctl imports. |
| [1.73](diagnostics/s173/) and [1.74](diagnostics/s174/) | The four selected libraries accounted for 37 imports. The G4 model found eight dependencies without a listed compatible candidate in the launchctl tree. |
| [1.75](diagnostics/s175/) through [1.77](diagnostics/s177/) | Static scans found selected instruction patterns in four of those eight libraries. The bootstrap handler model reached the version query calls. Indirect transfers limit what the model can establish. |
| [1.78 ChildLoad](diagnostics/s178/) | On the G3 both Bash controls exited 0. The original sh and launchctl children each reported an incompatible CPU subtype and status 133. Either could produce the earlier message. |
| [1.79 ShellMode](diagnostics/s179/) | All five Bash invocations passed on the G3, including POSIX login mode with input from a pipe. This check used Bash under different names. |

## 1.70 PID1Trial

**iBook G3 · PID 1 handoff confirmed. Single-user startup failed.** This run used [PID1Trial](diagnostics/s170/), a single `-s` boot on the spare. The G4 prepared a separate PowerPC slice of Apple’s launchd with subtype 0 in place of 10. The header change invalidated the copy’s signature. The original file, instructions and initializer address stayed unchanged. The trial did not change signature enforcement settings.

| Observation | What it establishes |
| --- | --- |
| Sahara announced PID 1 and requested the trial executable. | The supervisor reached the handoff request. |
| The kernel reported `p=1[launchd.s170]` and cleared `CS_VALID`. | PID 1 had switched to the trial image. |
| dyld listed the trial image, libbsm, libgcc, libSystem and libmathCommon. | The loader progressed beyond the earlier [1.30 stop](#130-consolehandoff). |
| dyld announced the call to `0x103e8` in `/sbin/launchd.s170`. | The loader reached the initializer call. Its return and entry into main remain unconfirmed. |
| `dyld: incompatible cpu-subtype` appeared, followed by disk sync and `MACH Reboot`. | No single-user prompt appeared. The message supplied no process name, fault PC or wait status. |

**Recovery on the G4.** The restore started in ARMED, verified the original Sahara supervisor and reported RESTORED. A separate readback reported BASELINE. This verifies the startup files checked by the script. It makes no claim about other operating system writes during the trial.

**Offline.** The 32 host tests cover console behavior and switching and recovery with temporary files. [Recovery instructions](diagnostics/s170/RECOVERY.txt) accompany the source. The earlier InitReplay proposal was skipped.

## 1.61 PipeBoth

**iBook G3 · Passed.** [Both readers](diagnostics/s161/) appeared together with one byte in A and three in B. Draining A left B with three bytes. Draining B first left A with one. Each final poll was quiet. The earlier host run covered 57 tests and 800 modeled cases.

### Pipe and initializer checks through 1.69

The following child tests passed on the iBook with the root checked read-only and the shell retained. Each stage’s two controls and two probes reported status 41 with matching markers and library paths.

| Stage | Observed result |
| --- | --- |
| [1.62 PipePartial](diagnostics/s162/) | Reading one byte from B changed the pair from A1 B3 to A1 B2. Both drain orders passed. |
| [1.63 PipeTopUp](diagnostics/s163/) | Adding a byte to B changed A1 B2 to A1 B3. Both drain orders passed. |
| [1.64 PipeEqual](diagnostics/s164/) | A2 B1 became A2 B2. The queue correctly identified the remaining reader even with equal counts. |
| [1.65 InitCheck](diagnostics/s165/) | The entry check saw the initializer flag. The scan found 212 slots at both stages. |
| [1.66 InitCalls](diagnostics/s166/) | The process ID stayed stable and string length matched across initialization and entry. |
| [1.67 InitHeap](diagnostics/s167/) | Both zeroing and copying checks passed through entry and cleanup. |
| [1.68 InitQueue](diagnostics/s168/) | The late poll and both early and late empty polls returned zero. Cleanup succeeded. |
| [1.69 InitPipe](diagnostics/s169/) | Both timings reported four bytes ready, a quiet queue after draining and successful close. |

## 1.60 PipePair

**iBook G3 · Passed.** One kqueue watched both pipe readers. Only one pipe held data at a time. The [AB and BA probes](diagnostics/s160/) identified the active descriptor, its tag and the available byte count in both orders. Each drain left the queue quiet while the writers remained open.

| Run | Observed on the G3 |
| --- | --- |
| A and A2 | The 1.59 open control reported 4 bytes, then 1, a quiet queue and EOF at 0. |
| B | Pipe A had 1 byte, then quiet. Pipe B had 3 bytes, then quiet. |
| C | Pipe B had 3 bytes, then quiet. Pipe A had 1 byte, then quiet. |

All four runs returned 41 with matching markers and library paths. The read-only root check passed and the PID 2 shell returned under the Sahara supervisor. Apple’s `launchd` was not started.

**Offline.** The [1.60 tests](diagnostics/s160/test_stage160.py) passed 55 host checks. A PowerPC instruction model ran 648 cases with simulated library results. A mock volume passed 60 rejection checks and a repeat staging check.

**G4 preparation.** The builder checks the installed 1.59 files and stages two probes and a wrapper under `/s160`. The hardware findings above come from the G3 console. No separate G4 result is claimed here.

## 1.51 QueueCheck

**iBook G3 · Passed.** A child created and closed a queue. A second child polled an empty queue with a zero timeout and received zero events. Both 1.50 copy controls passed. The [offline tests](diagnostics/s151/) covered 36 host checks and 444 modeled cases.

### Pipe behavior on the iBook G3

The following checks all completed on the read-only root. Both controls and both probes in each run returned 41 with matching markers and library paths. Each run retained the shell.

| Test | Observed result |
| --- | --- |
| [1.52 PipeReady](diagnostics/s152/) | The write filter returned 1 then 1 event in level mode and 1 then 0 in one-shot mode. |
| [1.53 PipeDrain](diagnostics/s153/) | Readiness counts were 0, 1, 0 for a full drain and 0, 1, 1, 0 for split reads. |
| [1.54 PipeEOF](diagnostics/s154/) | Closing the writer produced EOF on an empty pipe. With data buffered, EOF was already visible before the drain (`early=1`). |
| [1.55 PipeTail](diagnostics/s155/) | With EOF set, available bytes fell from 4 to 2 to 0 in halves and from 4 to 0 one byte at a time. |
| [1.56 PipeClose](diagnostics/s156/) | Closing midway left 2 bytes with EOF. Draining before close produced a quiet poll, then EOF at 0. |
| [1.57 PipeRefill](diagnostics/s157/) | After the first byte was read, the queue went quiet. Refilling exposed 3 bytes. Closing before the second drain showed EOF with 3 bytes left. |
| [1.58 PipeAppend](diagnostics/s158/) | The count changed from 2 to 1 to 3 as the child read one byte and appended two. Both close timings matched. |
| [1.59 PipeBurst](diagnostics/s159/) | Two consecutive writes exposed 4 bytes. A read across the write boundary left 1. With the writer closed, EOF accompanied counts of 4, 1 and 0. |

## 1.50 HeapCalls

**iBook G3 · Passed.** The shell ran as PID 2 under the Sahara supervisor with a read-only root. Both 1.49 length controls passed. The first child confirmed that `calloc(4, 4)` supplied 16 zero bytes. The second verified the destination pointer returned by `memcpy`, the 12 copied bytes and the four untouched zeros. Each child printed its marker after `free` returned. All four runs returned 41 with the expected markers and library paths. The prompt returned.

**Offline.** The [1.50 tests](diagnostics/s150/test_stage150.py) passed all 36 checks. An instruction model covered 477 cases with simulated library results. This small aligned copy does not establish general allocator behavior or whether memory was reclaimed.

## 1.48–1.49 Import slots and calls

**iBook G3.** In 1.48 the six-slot and 212-slot programs reported every pointer nonzero. Both controls and both tests matched. In 1.49 a child obtained the same PID above 2 twice and a second child measured the expected 20 bytes with `strlen`. The 212-slot control passed before and after. Each run returned 41 with matching paths and marker. Both checks retained the shell.

The project programs requested all tested pointers at load time. These results leave deferred binding and other imported functions untested.

## 1.46–1.47 G4 static checks

The first 1.46 reader stopped because Leopard’s Python lacked `tuple.index`. The [1.46A fix](diagnostics/s146/startup146.py) uses a provider lookup table. The G4 matched 212 executable and 84 library imports by name. In 1.47 all seven library identity and minimum version checks matched. The original executable had 206 lazy pairs and six non-lazy pointers. These were file inspections only.

## 1.42–1.45 G3 loader tests

| Check | Observed on the iBook G3 |
| --- | --- |
| 1.42 G3Pair | The subtype 0 marker returned 41 before and after subtype 10 produced `incompatible cpu-subtype` and status 133. |
| 1.43 LibraryPath | Without the compatibility path, the same subtype 0 program stopped at the system libSystem with no matching architecture. Restoring the path restored the marker. |
| 1.44 LoaderMatrix | Subtype 10 produced the CPU subtype diagnostic with either path setting. Subtype 0 reproduced both 1.43 outcomes. The final control passed. |
| 1.45 LaunchLibraries | The three-library marker stopped at the system libbsm with status 133. Adding the existing 0.79 library directory to the child’s search path yielded the marker and status 41. Both controls passed. |

These are shell statuses from project programs. The two loader messages distinguish failures that both returned 133. They do not identify the rejected image in the [1.30 PID 1 trial](#130-consolehandoff).

**G4 preparation.** The available 1.44 report stopped at the mount check. The later G3 console confirmed the matrix run. No successful G4 staging result is inferred from a G3 photo.

## 1.41 SubtypePair

**G4 hardware.** Both project markers printed the expected text and returned 41 without a loader diagnostic. The files differed only in the CPU subtype byte. The G3 comparison used a different library environment.

## 1.40 ConsoleCompare

**iBook G3.** The restored spare returned to the Sahara console. The shell reported PID 2 under PID 1. The mount check returned zero and showed a read-only HFS root and devfs. Both child commands inherited the console’s existing compatibility library path.

| Command | Observed output | Shell status |
| --- | --- | --- |
| `/bin/bash -c 'echo S140-A'` | `S140-A` | 0 |
| `/bin/echo S140-B` | `dyld: incompatible cpu-subtype` with no standalone marker | 133 |

The prompt returned after each command. The same diagnostic seen in [1.30](#130-consolehandoff) can occur outside PID 1. Bash and echo differ in code and dependencies. The result leaves the rejected image in 1.30 unresolved. No Apple service manager was started in 1.40. The value 133 is a shell status. No supervisor wait word or fault PC was reported.

**G4 preparation.** The [read-only preflight](diagnostics/README.md#140-consolecompare) verified the restored spare, the mount helper and its library, and five compatibility libraries. Bash declared PPC32 subtype 0 and echo declared subtype 10.

**Offline checks.** All 110 package tests passed. A simulated volume also passed 15 rejection checks, including a changed utility subtype and a changed mount helper.

## 1.31–1.39 G4 inspection

- **1.31–1.34.** The saved Apple executable declared subtype 10 and the guarded checkpoint declared 0. The PPC32 slices also differed at 3,753 bytes beyond the fixed header. Static entry walks found ten selected instruction matches in the original and none in the checkpoint.
- **1.35–1.37.** A tuple-counting error stopped the first 1.35 report. Version 1.35A corrected the reporter. Extending the scan past 16 words found the shell store at +160 on word 17. The apparent gap disappeared for every modeled alignment.
- **1.38.** The four loader initializer paths together covered 218 words in `__StaticInit` and 1,955 in `__text`. There were no selected matches. Five transitions left those sections and 25 indirect transfers remained unresolved.
- **1.39.** All eight candidate utilities and the separately inventoried sysctl declared subtype 10. There was no matched pair. These were G4 file inspections and models only.

## 1.30 ConsoleHandoff

**iBook G3.** After selecting the FireWire root, the console reported Sahara at PID 1 and then the request for the original Apple `launchd` with `-s`. The next visible line was `dyld: incompatible cpu-subtype`. No single-user prompt or Apple startup was confirmed. This trial did not use the earlier PID 2 checkpoint. There is no fault PC or wait status to compare.

**G4 preparation and recovery.** Versions 1.27–1.29 inspected the restored spare. All 96 differing libSystem sites in the cache matched the on-disk system copy. This comparison cannot show which image ran. Version 1.30 verified the two uncached launchctl paths on disk, the original Apple file and the saved supervisor. After the trial the G4 reported `BASELINE`, confirming the original Sahara supervisor was active again. The [1.40 console check](#140-consolecompare) later confirmed recovery on the G3.

**Offline checks.** The 47 [inspection and console tests](diagnostics/README.md#130-consolehandoff) passed. The simulator stops at the handoff request. Only the physical G3 supplied the loader error.

## 1.21–1.26 Child job checks

**G4 only.** All six stages passed installation and readback. The scripts changed while the checkpoint and companion library stayed identical. Both wait orders returned shared pipeline statuses `0,7,3,3`. By 1.26, job C ran after B recovered and stayed blocked after a failed or skipped retry. No G3 pass is claimed for these six versions.

## 1.20-ChildDualRetry · Passed

**iBook G3.** On a read-only HFS root, `s120 check` showed `AB-BA=1/3 BA-AB=1/3` and returned to `SaharaG3#`. Both groups deliberately failed on the first attempt. In each wait order the shared job ran only when both groups recovered on retry. It skipped the other three cases.

The separate acceptance run replaced the diagnostic shell at PID 2. Both the fault PC and exception subcode matched the intended `0x000158cc`. LR was `0x0000a40c`, the exception code was 2 and the raw wait status was 4. The Sahara supervisor at PID 1 reported completion.

**G4 preparation.** The [ten fresh installs from 1.11 through 1.20](diagnostics/README.md#111-childjobmatrix) passed. Each script matched its package. The checkpoint and library hashes stayed the same. Only 1.20 in this batch ran on the iBook G3.

**Offline simulation.** The 1.20 standalone and capture-backed suites each passed 156 tests. In 32 separate timing trials neither retry started while either original group was running.

## 1.10-ChildJobJoin · Passed

**iBook G3.** On a read-only HFS root, `s110 check` showed `0/0/run 7/0/skip 0/3/skip` and returned to the prompt. Both jobs recovered in the first trial. In the second the left job exhausted its retry, and in the third the right job stopped immediately. Only the first trial ran the shared follow-up.

The separate acceptance run replaced the diagnostic shell at PID 2 under PID 1. The fault PC and exception subcode both matched the planned `0x000158cc`. LR was `0x0000a40c`, the exception code was 2 and the raw wait status was 4. The supervisor finished. Sahara remained at PID 1 throughout.

**G4 preparation.** The [1.01–1.10 checks](diagnostics/README.md#101-childrelay) passed. Version 1.03 was verified in place. The other nine reports recorded fresh installs. Each staged script matched its package, and the checkpoint and library hashes stayed unchanged. Only 1.10 in this batch ran on the G3.

**Offline simulation.** Both 1.10 suites passed 127 tests each. Six controlled trials exercised both job completion orders. The checkpoint model retained the 0.70 plan.

## 1.00-ChildPipeline · Passed

**iBook G3.** The first console photo shows a read-only HFS root, the token checks, waits by PID in the order B=7, C=3, A=0 and two successful pipelines. Each consumer checked 32 records. X returned producer and consumer statuses 7 and 0. Y returned 0 and 7. Both 7s were intentional. The shell returned to the prompt.

The second photo shows the diagnostic replacing the shell at PID 2 under PID 1. The fault PC and exception subcode matched `0x000158cc`. LR was `0x0000a40c`, SRR1 was `0x0008f030`, the exception code was 2 and raw wait status was 4. The supervisor finished. Sahara retained PID 1 throughout.

**G4 preparation.** All 94 report lines matched. Bash verified both pipelines. The three files matched their expected hashes and modes after sync. The PowerPC checkpoint was identical to 0.90.

**Offline testing.** The standalone and capture-backed suites each passed 99 tests. In the simulated shell, `s100 check` returned to the prompt and `s100 acc` reached the mock checkpoint. The [diagnostic notes](diagnostics/README.md#100-childpipeline) describe the checks.

## 0.91–0.99 · G4 preparation

All nine G4 reports passed. The [host tests](diagnostics/README.md#091-childstreams) covered separate streams, closing one direction of a pipe, simultaneous input and output, and replacing one child while the other stayed alive. These versions have no separate G3 results.

## 0.90-ChildWait · Passed

**iBook G3.** The console showed the diagnostic shell at PID 2 under PID 1 handing off to the 0.90 checkpoint. The fault PC and exception subcode both matched `0x000158cc`. LR was `0x0000a40c`, the exception code was 2, raw wait status was 4 and the Sahara supervisor finished.

**Evidence for the child check.** The PASS line scrolled away before the tester could read it. The [verified wrapper](diagnostics/c_90.sh) returns before the photographed handoff unless the tokens and saved-PID waits match B=7, C=3 and A=0. The wait sequence is inferred from that control flow. Actual exit order was unconstrained. Sahara stayed at PID 1.

**G4 preparation.** The 85-line report directly confirmed the Bash result. The three file hashes and modes matched on readback. The checkpoint matched 0.80 byte for byte.

**Offline testing.** The standalone and capture-backed suites each passed 69 tests. In 21 simulated wrapper cases only the valid case reached the mock checkpoint.

## 0.81–0.89 · G4 preparation

All nine reports passed. The [host checks](diagnostics/README.md#081-childorder) covered independent child replies, replacement, retry limits, exit order and pipe handling. These stages have no separate iBook results.

## 0.80-ChildStatus · Passed

**iBook G3.** The tester confirmed the [Bash child check](diagnostics/c_80.sh) passed with distinct tokens and exit codes 0 and 7. The diagnostic then reached the intentional stop. The reported fault PC and exception subcode both matched `0x000158cc`. Raw wait status was `4` and the supervisor finished. Bash collected the child results before the PID 2 checkpoint ran. Sahara remained at PID 1.

**G4 preparation.** All seven volume checks agreed. Readback verified the script, checkpoint and library on the test SSD. The checkpoint matched 0.70 byte for byte. The G4 Python child check passed separately.

**Offline testing.** Both 0.80 suites passed 47 tests each. A simulated installation preserved earlier stages. The [stage notes](diagnostics/README.md#080-childstatus) describe the separate shell and checkpoint criteria.

## 0.79A–D · Spare clone restored

The clone booted to the console before the trial. The G4 verified the saved supervisor and original Apple executable. With the Apple copy active, the last visible G3 line identified the BSD root device. No fresh crash evidence was found in the files checked. The screen and timestamps do not establish whether Apple’s `launchd` ran.

The first offline check looked one directory too high for the math library. The corrected G4 check verified `/usr/lib/system/libmathCommon.A.dylib` and its reference in `libSystem`. The G4 restored and verified the supervisor. The tester then confirmed shell PID 2 and parent PID 1 on the G3. This verifies console recovery only.

## 0.71–0.79 · G4 preparation verified

**G4 preparation.** All nine stages passed. The G4 checked the 0.70 reference before and after each install. Each staged checkpoint matched 0.70 byte for byte. The installed scripts had mode `0644`, the checkpoint and library had mode `0755`, and the supervisor matched the 0.8 reference. See the [changes by stage](diagnostics/README.md#g4-preparation-through-079).

**G4 process test.** In 0.79, two Python children each signaled readiness and waited for release. Their parent collected exit 0 and the intentional nonzero exit 7. This exercised the host’s process APIs.

**Offline testing.** The standalone and capture-backed 0.79 suites each passed 46 tests. In a temporary volume simulation the installer preserved existing entries in all six late file and symbolic link collisions.

Stages 0.71 through 0.79 were preparation steps. The next iBook checkpoint was 0.80.

## 0.70-QueueIsolation · Passed

**iBook G3 hardware.** The supervisor remained at PID 1. The PID 2 diagnostic loaded [`/s70/launchd-checkpoint`](diagnostics/README.md#070-queueisolation) and `/s70/libbsm.dylib`. Execution continued after the code-signing warning and reached the deliberate success stop.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x000158cc` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The combined diagnostic checked a queued message across port removal. It required the former set to time out and have no members, then verified one direct delivery and a later delivery after the port rejoined. Service callbacks stayed disabled. The screen records the final stop. It does not show each intermediate count.

**G4 preparation.** Versions 0.61 through 0.70 matched their expected checkpoint hashes and file modes. From 0.69, the installer also read the installed files and checked the supervisor after sync. Versions 0.61 through 0.69 have no separate G3 pass.

**Offline simulation.** Both 0.70 suites passed 37 test methods each. Replay reached the same PC and LR. The [stage record](diagnostics/README.md#queue-isolation-and-readback) lists the individual hashes.

## 0.60-FinalDepth · Passed

**iBook G3 hardware.** The supervisor stayed at PID 1 while the diagnostic shell at PID 2 ran [`/s60/launchd-checkpoint`](diagnostics/README.md#060-finaldepth). The loader continued after a code-signing warning. The checkpoint reached its deliberate stop.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00015858` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The combined test checked queued removal, direct receipt, a second rejoin and delivery through the set. After the last membership query and array release, the queue count was zero. This run exercised the private diagnostic with service callbacks disabled.

**G4 preparation.** Both verification passes matched the offline checkpoint hash for each version from 0.51 through 0.60. Only 0.60 ran on the iBook in this group. [Stage details and hashes](diagnostics/README.md#queued-messages-after-removal) distinguish the intermediate builds.

## 0.50-RejoinConfirm · Passed

**iBook G3 hardware.** The 800 MHz iBook loaded [`/s50/launchd-checkpoint`](diagnostics/README.md#050-rejoinconfirm) as PID 2 under the PID 1 supervisor. A code-signing warning appeared before the loader mapped the executable. Execution continued to the planned stop.

| Field | Observed |
| --- | --- |
| Fault PC (SRR0) | `0x000066a0` |
| Exception subcode | `0x000066a0` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The combined run checked direct receipt while detached, isolation from the former set, rejoining, ordered delivery and queue depths of 2, 1 and 0. After the final timeout the set still contained exactly the original member. Service callbacks remained disabled. Only the combined 0.50 build ran on the iBook in this series.

**G4 preparation.** Both verification passes matched the offline 0.50 checkpoint. All ten overlay copies matched. The installed script had mode `0644` and the checkpoint and library each had mode `0755`. Earlier stages 0.41–0.49 were prepared and checked separately on the G4.

**Offline simulation.** The standalone and capture-backed 0.50 suites each passed 156 positive cases and 2,548 fault combinations. The replay reproduced the observed PC and LR. The modeled calls do not measure hardware timing.

## 0.40-QueueDrain · Passed

The 800 MHz iBook G3 ran [`/s40/launchd-checkpoint`](diagnostics/README.md#040-queuedrain) as PID 2 under the supervisor. The diagnostic reached its deliberate stop after the queue checks, a successful reply, clean child exit and worker checks. The console showed a code-signing warning before the loader mapped the executable. Execution continued to the expected result.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x0000a420` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

Both G4 verification passes matched the offline build. The physical result confirms the combined 0.40 path. The separate 0.37, 0.38 and 0.39 builds passed offline tests and G4 installation checks only. Service dispatch remains disabled.

## 0.36-IdleMember · Passed

The iBook ran [`/s36/launchd-checkpoint`](diagnostics/README.md#036-idlemember) as PID 2 under the PID 1 supervisor. The demand set contained exactly the new receive port. Its queue was empty at the time of inspection. The handler released the member array, the client checked the success reply and the parent confirmed a clean client exit. Service callbacks stayed disabled.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x0000a430` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The PC and subcode match the planned stop for 0.36. The previous build stopped four bytes later at `0x0000a434` with the same wait status.

## 0.35-DemandStatus · Passed

The iBook ran [`/s35/launchd-checkpoint`](diagnostics/README.md#035-demandstatus) as PID 2. The handler recognized request `137001`, queried the demand port set and verified a count of zero. The client checked reply `137101` and a zero return code. The count stayed local to the server. No service callbacks ran.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x0000a434` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a40c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.34-HandlerSeries · Passed

The iBook ran [`/s34/launchd-checkpoint`](diagnostics/README.md#034-handlerseries) as PID 2. The same child sent 16 unknown requests and checked all 16 rejection replies in order. It reused its reply port with a new send-once right for each exchange.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x0000a438` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a42c` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.33-Handler · Passed

The iBook ran [`/s33/launchd-checkpoint`](diagnostics/README.md#033-handler) as PID 2. A separate client used the inherited send right to reach the private handler at `0x93a0`. The handler rejected unknown request `0x5326` with `MIG_BAD_ID` (`-303`). The child verified reply `0x538a`.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ae4` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a428` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.32-CrossProcess · Passed

The G4 verified the standalone program and shell script in `/s32`. On the iBook, the shell confirmed a read-only HFS root and ran `/s32/cross-process` as PID 2 under PID 1. The child acquired the inherited send right. The parent verified the request ID and child PID, and the child checked the reply and its empty queue. The parent reaped PID 5, verified the empty request queue and exited cleanly.

| Field | Observed |
| --- | --- |
| Diagnostic | `Sahara 0.32 PASS - cross-process Mach round trip` |
| Child PID | `0x00000005` |
| Raw wait status | `0x00000000` |
| Exception | `No exception message captured` |
| Final line | `Sahara Leopard: supervisor finished` |

This [single round trip](diagnostics/README.md#032-crossprocess) tested a standalone parent and child. The [0.33 test](#033-handler--passed) extended this approach to the diagnostic `launchd` handler.

## 0.31-Series · Passed

The G4 verified all 25 edits twice. On the iBook, `/s31/launchd-checkpoint` ran as PID 2 and completed [16 exchanges](diagnostics/README.md#031-series) over two private ports in the same process. The handler rejected each unknown request with code `-303`. The diagnostic matched every reply to its request, checked both queues for leftover messages and verified both worker markers. Service dispatch stayed disabled.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ae0` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.30-ReplyPort · Passed

The G4 verified all 31 edits twice. The iBook ran `/s30/launchd-checkpoint` as PID 2 under the Sahara supervisor. The [two-port test](diagnostics/README.md#030-replyport) checked that the handler used the return address from the request. The diagnostic received the expected rejection on the separate reply port, checked the request queue timeout and verified both worker markers. Service dispatch stayed disabled.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007adc` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.29-RoundTrip · Passed

The G4 verified all 51 edits twice. The iBook ran `/s29/launchd-checkpoint` as PID 2 under the Sahara supervisor. The [private round trip](diagnostics/README.md#029-roundtrip) checked the received reply’s size, port, ID `0x538a`, return code `-303` and header. A third receive timed out on the empty queue and both worker checks passed. The diagnostic set the reply destination itself. It did not start services.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ad8` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.28-Reply · Passed

The G4 verified all 38 edits twice. The iBook ran `/Sahara28/launchd-checkpoint` as PID 2 under the Sahara supervisor. The [private handler](diagnostics/README.md#028-reply) returned false for message ID `0x5326`. Its in-memory reply had the expected size of 36 bytes, ID `0x538a`, return code `-303` and no destination. The empty-queue timeout and both worker checks also passed. This test did not send the reply or start services.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ad4` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.27-Route · Passed

The G4 verified all 24 edits twice. On the iBook, `/Sahara27/launchd-checkpoint` ran as PID 2 under the existing supervisor. The [lookup test](diagnostics/README.md#027-route) found the registered handler at `0x93a0` within the bounds of the private port table. The handler call remained disabled.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ad0` |
| SRR1 | `0x0008f030` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

## 0.26-Loop · Passed

The G4 verified the 68 planned edits and installed the diagnostic copies. On the iBook, `/Sahara26/launchd-checkpoint` ran as PID 2 under the existing supervisor. The final console lines matched the 0.26 target.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007acc` |
| Link register | `0x0000a1d4` |
| Exception code | `0x00000002` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The [loopback diagnostic](diagnostics/README.md#026-loop) checked a 24-byte message, an empty receive timeout and both worker markers. The link register points just past the receive call at `0xa1d0`. This exchange stayed inside one process. The normal service callback and job dispatch paths were disabled.

## 0.25a-Private · Passed

The private manager and receive-buffer test reached its intended stop. The supervisor reported these values on the iBook.

| Field | Observed |
| --- | --- |
| Fault PC and exception subcode | `0x00007ac8` |
| Link register | `0x0000a3d8` |
| Raw wait status | `0x00000004` |
| Final line | `Sahara Leopard: supervisor finished` |

The test includes the private manager path, receive-buffer setup and both worker markers. Service dispatch and the main receive loop remain outside this checkpoint.

## 0.25-Private · Stopped early

The first run stopped at `0x00007ba0` with the same raw wait status as the later pass. That address was also the start of valid socket setup. Restoring one instruction there let 0.25a reach the intended stop. This is why wait status alone cannot establish a pass.

## 0.24-Fast-RO · Passed

The read-only sweep reached `0x00007ac4` after the mount check was corrected to recognize the iBook's `root_device` output. This test deliberately omitted the filesystem-dependent IPC listener.

## Earlier milestones

| Stage | What the iBook showed |
| --- | --- |
| 0.23 | Main return and both worker event API markers at `0x00008f60` |
| 0.20–0.22 | Thread creation at `0x00008f20`, then worker and event API checks at `0x00008f4c` in separate builds |
| 0.16–0.19 | Direct invocation rejected as expected, followed by supervised kqueue, port allocation, Mach right and pre-thread checkpoints |
| 0.11–0.15 | Initializer, entry point and early main checkpoints in the diagnostic copy of `launchd` |
| 0.9 | `uname`, `echo` and `cat` exited successfully. The first `ls` run stopped at `0x00004ed8`. |
| 0.7–0.8 | Bash first ran a command and then supported an interactive console under the supervisor. |
