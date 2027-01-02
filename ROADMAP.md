# Roadmap

## Hardware checkpoints

[1.20 ChildDualRetry](diagnostics/README.md#120-childdualretry) passed on the 800 MHz iBook G3. Keep the 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00, 1.10 and 1.20 stages and the private 0.36 capture for regression checks. Keep the root read-only and service callbacks disabled in diagnostic runs.

The [1.40 comparison](CHANGELOG.md#140-consolecompare) reproduced the [1.30 loader message](CHANGELOG.md#130-consolehandoff) in a child process. The shell returned on the restored spare. Keep the working drive separate.

The [1.70 trial](CHANGELOG.md#170-pid1trial) reached the loader’s initializer call for a modified copy of Apple’s `launchd` at PID 1. The iBook then reported a CPU subtype error and rebooted. The G4 verified restoration of the Sahara supervisor.

[1.90 ICUBuild](CHANGELOG.md#190-icubuild) recovered the build string on the G3. The [file and plist tests](CHANGELOG.md#from-system-files-to-a-sample-job) verified the system file and a five-field sample job. [2.00 LaunchData](CHANGELOG.md#200-launchdata) preserved the label in a local dictionary.

[2.01 through 2.08](CHANGELOG.md#local-launch-data-tests) exercised local data handling. [2.10](CHANGELOG.md#210-pid1trial) reached a diagnostic child under Apple’s launchd as PID 1. [2.12](CHANGELOG.md#212-pid1args) confirmed the argument order and the G4 restored the supervisor.

[2.20 ShellWait](CHANGELOG.md#220-shellwait) verified two parent wait results under Sahara. [2.21](CHANGELOG.md#221-shelleof) matched shell EOF and wait results. [2.30](CHANGELOG.md#230-shellbatch) verified repeated recovery in one shell. [2.40](CHANGELOG.md#240-photowait) added photo pauses and bounded retries. [2.50](CHANGELOG.md#250-shellbridge) checked fresh children after nonzero exits. [2.60](CHANGELOG.md#260-shellhandoff) verified PID continuity across shell replacement.

[2.70](CHANGELOG.md#270-shellinput) through [3.0.0](CHANGELOG.md#300-shellrelay) verified pipe input, inherited state, restored input and error recovery across Bash replacement. The G4 model identified the arguments for a candidate stock shell call.

[3.1.0](CHANGELOG.md#310-shellgate) and [3.2.0](CHANGELOG.md#320-shellparent) verified bounded retries and parent waits. [3.3.0](CHANGELOG.md#330-scalarcheck) compared a four-word model with byte references on the iBook.

[3.4.0](CHANGELOG.md#340-stackwindow) modeled the frame. After [3.5.0](CHANGELOG.md#350-scalarprobe) stopped, [3.5.1](CHANGELOG.md#351-entrystack) measured the entry alignment. [3.6.0](CHANGELOG.md#360-framepair) confirmed a 12-byte gap in the isolated rounded case. [3.7.0](CHANGELOG.md#370-scalarlane) and [3.8.0](CHANGELOG.md#380-callframe) checked the scalar sequence and call frame in isolated children. [3.9.0](CHANGELOG.md#390-recoverycheck) verified the recovery files.

[4.0.0](CHANGELOG.md#400-boothandoff) reached the single-user banner and passed `-sh` to a diagnostic. The G4 restored the supervisor and verified the baseline. [4.1.0](CHANGELOG.md#410-consoleshell) verified interactive keyboard input. [4.2.0](CHANGELOG.md#420-shellreturn) checked repeated launches after zero exit and EOF. [4.3.0](CHANGELOG.md#430-nativerelay) preserved each child PID across a PowerPC helper-to-Bash handoff. [4.4.0](CHANGELOG.md#440-relayreturn) checked nonzero exit, EOF and a fresh launch. [4.5.0](CHANGELOG.md#450-consoleio) checked console streams. [4.6.0](CHANGELOG.md#460-directconsole) verified a foreground keyboard handoff with no separate report channel. [4.7.0](CHANGELOG.md#470-pidcheck) checked the PID inside the shell. [4.8.0](CHANGELOG.md#480-autoconsole) and [4.9.0](CHANGELOG.md#490-autoreturn) tested automatic console detection, end of input and relaunch under the supervisor.

[5.0.0](CHANGELOG.md#500-bootconsole) reached Bash during single-user startup and accepted one keyboard response. The G4 confirmed the restored supervisor and clear trial paths.

[5.1.0](CHANGELOG.md#510-consolewait) measured status 46 under the restored supervisor. [5.2.0](CHANGELOG.md#520-waitroute) traced the trial’s unconditional branch after the wait call. [5.3.0](CHANGELOG.md#530-sleepcheck) verified two calls to `sleep(1)` in a separate child.

[5.4.0](CHANGELOG.md#540-waitsleep) combined a child wait and two sleeps in one PowerPC parent. [5.5.0](CHANGELOG.md#550-keywait) added the keyboard shell to that sequence. [5.6.0](CHANGELOG.md#560-loopwait) verified three calls from one location with the wait status at SP+56.

[5.7.0](CHANGELOG.md#570-tracewait) identified the import differences. [5.8.0](CHANGELOG.md#580-boundarywait) and [5.9.0](CHANGELOG.md#590-linkedwait) traced the keyboard wait and linked calls. [6.0.0](CHANGELOG.md#600-lazywait) verified the existing lazy stubs with a fixed child under Sahara.

[6.2.5](CHANGELOG.md#625-lazykeyboard) combined the keyboard relay and lazy stubs. [6.5.0](CHANGELOG.md#650-directhold) delayed validation until the three sleep calls had returned. Both ran under the restored Sahara supervisor.

[6.7.5](CHANGELOG.md#675-branchhold) took the historical wait branch directly to `0x811c`. [7.0.0](CHANGELOG.md#700-loopreturn) also exercised the backward branch at `0x8124` twice. Both completed three sleeps and returned to the read-only supervisor.

[7.2.5](CHANGELOG.md#725-warmwait) ran two children in sequence under one parent. [7.5.0](CHANGELOG.md#750-twinwait) verified both distinct wait PIDs and both exit statuses through the three-sleep hold.

[7.7.5](CHANGELOG.md#775-afterlogout) verified that the parent could fork and reap another child after keyboard logout and three sleeps. [8.0.0](CHANGELOG.md#800-secondshell) launched a second, noninteractive Bash process on the same terminal under the same parent.

[8.2.5](CHANGELOG.md#825-secondlogin) ran a second interactive login with a fixed command. [8.5.0](CHANGELOG.md#850-twokeys) confirmed that both successive login shells can accept distinct keyboard replies under the supervisor.

## 9.0.0 single-user boot test

[8.7.5](CHANGELOG.md#875-waittrace) verified the wait and three sleeps under supervision. [9.0.0](CHANGELOG.md#900-boottrace) reached the single-user keyboard shell, then rebooted after logout. A successful hold remains open.

## 9.5.0 console and reboot paths

[ConsoleMap](CHANGELOG.md#925-consolemap) and [PathCheck](CHANGELOG.md#950-pathcheck) connected two observations to the 9.0.0 images. The child replaces the console on the modeled shell path. PID 1 has a possible fatal-signal route to reboot after three seconds. The recording alone cannot identify the caller.

## 10.0.0 post-logout reporting

[9.7.5](CHANGELOG.md#975-freshconsole) verified fresh output under supervision. [10.0.0](CHANGELOG.md#1000-bootreturn) confirmed the startup parent could collect PID 3 and report it over a new console descriptor. The G4 confirmed the restored baseline after the reboot.

## 10.5.0 child cleanup

[EventMap](CHANGELOG.md#1025-eventmap) found two groups of vector instructions in launchd. [WaitPaths](CHANGELOG.md#1050-waitpaths) separated the flag-controlled route from the wait error route. Both remain possible explanations for the reboot.

## 11.0.0 after logout

[10.7.5](CHANGELOG.md#1075-scalarcheck) matched both scalar clears on the G4. [11.0.0](CHANGELOG.md#1100-scalarboot) reached `K12345 HOLD` on the iBook. After at least 30 seconds at the marker the operator shut down manually. The G4 confirmed restoration with `S1100 STATUS BASELINE`.

## 11.5.0 event queue setup

[ReturnMap](CHANGELOG.md#1125-returnmap) separated the original clean-exit route from the retry route. [QueueMap](CHANGELOG.md#1150-queuemap) matched the two event records in the clean-exit path and stopped before the signal handler change.

## 12.0.0 queue registration on the G3

[11.7.5](CHANGELOG.md#1175-queuepair) checked both registrations on the G4. [12.0.0](CHANGELOG.md#1200-queueboot) exercised them after a clean shell exit on the iBook. The queue closed before the 30-second hold. Delivery remains an independent question.

The G4 verified the restored supervisor after the trial. Retain the 11.0.0 control.

## 12.5.0 hostname and loopback preparation

[SignalMap](CHANGELOG.md#1225-signalmap) and [HostnameMap](CHANGELOG.md#1250-hostnamemap) traced the proposed hostname setting on the G4. A simulated success reached the first IPv4 datagram socket request. No interface was configured.

[12.7.5 LoopbackMap](CHANGELOG.md#1275-loopbackmap) matched all six simulated socket and query paths. In [13.0.0 LoopbackBoot](CHANGELOG.md#1300-loopbackboot) the iBook read the flags and closed the socket. The interface was up. The G4 confirmed recovery.

The G4 traced the [IPv4 address](CHANGELOG.md#1325-addressmap), [IPv6 flags](CHANGELOG.md#1350-ipv6map) and [IPv6 address](CHANGELOG.md#1375-ipv6address) requests in the startup template. [14.0.0 IPv6Boot](CHANGELOG.md#1400-ipv6boot) confirmed that the iBook could read the loopback flags through an IPv6 socket. The G4 verified recovery. Address assignment and packet delivery remain untested.

## 15.0.0 normal startup and helper compatibility

The [14.2.5 through 14.7.5 G4 checks](CHANGELOG.md#1475-startupargs) identified the normal System branch. [15.0.0 VerboseBoot](CHANGELOG.md#1500-verboseboot) reached it on the iBook and halted after CPU-subtype errors and `fsck failed!`.

The G4 confirmed the restored supervisor with `S1500 STATUS BASELINE`. Keep the verified clone offline.

## 16.0.0 supervised CPU query

The G4 [identified the subtype mismatch](CHANGELOG.md#1550-subtypecheck) and [verified the mount comparison](CHANGELOG.md#1575-slicematch). The iBook then [ran a private sysctl](CHANGELOG.md#1600-sysctlprobe) with the three expected libraries and returned CPU values 18 and 9. The settings loop in normal startup remains untested with the private helper.

## 17.0.0 filesystem tool startup

The [G4 analysis](CHANGELOG.md#1675-helperargs) traced the absolute HFS path and argument layout. [17.0.0](CHANGELOG.md#1700-optionprobe) confirmed that a private `fsck` can load on the iBook and reject an invalid option. The HFS helper was deferred at that checkpoint.

## 18.0.0 HFS usage output

[UsageProbe](CHANGELOG.md#1800-usageprobe) confirmed that the private HFS helper loaded and returned status 1 after printing all twelve help messages. The [G4 analysis](CHANGELOG.md#1775-usagemap) explains why the diagnostic uses direct output. The two private programs have run separately. Their normal startup handoff remains unverified.

1. Trace the startup template’s `execvp` site at `0x6648` on the G4. Look for callers and argument references for `sysctl` and `fsck`. Distinguish this lookup from the front end’s absolute `/sbin/fsck_hfs` path.
2. Verify the test volume independently before another normal startup. Preserve the filesystem check and the recovery path.
3. Establish which libraries and executables the normal startup child actually uses before attributing the 15.0.0 halt to one file.

The cause of the 1.70 reboot also remains unresolved.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Preserve the G4 recovery procedure and verify the restored supervisor after every startup trial.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
