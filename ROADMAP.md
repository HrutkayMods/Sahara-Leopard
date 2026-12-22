# Roadmap

## Hardware checkpoints

[0.80 ChildStatus](diagnostics/README.md#080-childstatus) passed on the 800 MHz iBook G3. Keep the 0.40, 0.50, 0.60, 0.70 and 0.80 stages and the private 0.36 capture for regression checks. Keep the root read-only and service callbacks disabled in diagnostic runs.

The [spare clone trial](CHANGELOG.md#079ad--spare-clone-restored) established recovery to the console. Determine how far startup gets after BSD root selection before drawing conclusions about Apple’s `launchd` as PID 1. Keep the working drive separate from boot experiments.

Next, verify [0.81 ChildOrder](diagnostics/README.md#081-childorder) on the G4. Confirm B exits before A, A responds after B exits and the staged files survive readback. This check runs under the G4 user account.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
