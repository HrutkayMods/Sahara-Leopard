# Roadmap

## Hardware checkpoints

[1.20 ChildDualRetry](diagnostics/README.md#120-childdualretry) passed on the 800 MHz iBook G3. Keep the 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00, 1.10 and 1.20 stages and the private 0.36 capture for regression checks. Keep the root read-only and service callbacks disabled in diagnostic runs.

The [1.40 comparison](CHANGELOG.md#140-consolecompare) reproduced the [1.30 loader message](CHANGELOG.md#130-consolehandoff) in a child process. The shell returned on the restored spare. Keep the working drive separate.

The [1.70 trial](CHANGELOG.md#170-pid1trial) reached the loader’s initializer call for a modified copy of Apple’s `launchd` at PID 1. The iBook then reported a CPU subtype error and rebooted. The G4 verified restoration of the Sahara supervisor.

Use [1.71 StartupDeps](diagnostics/README.md#171-startupdeps) on the G4 to compare the PowerPC subtypes and direct library requests of `launchctl` and the two shells on the restored spare. Record the identity of the failing executable before changing any startup helper. Track completion of the initializer, entry into the service manager, and a usable single-user prompt separately.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Preserve the G4 recovery procedure and verify the restored supervisor after every startup trial.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
