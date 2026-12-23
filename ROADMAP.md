# Roadmap

## Hardware checkpoints

[1.20 ChildDualRetry](diagnostics/README.md#120-childdualretry) passed on the 800 MHz iBook G3. Keep the 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00, 1.10 and 1.20 stages and the private 0.36 capture for regression checks. Keep the root read-only and service callbacks disabled in diagnostic runs.

The [spare clone trial](CHANGELOG.md#079ad--spare-clone-restored) established recovery to the console. Determine how far startup gets after BSD root selection before drawing conclusions about Apple’s `launchd` as PID 1. Keep the working drive separate from boot experiments.

Next, verify [1.21 ChildSharedStatus](diagnostics/README.md#121-childsharedstatus) on the G4. Both wait orders should report `0,7,3,3`. Check all three installed files after sync.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
