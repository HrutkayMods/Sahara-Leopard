# Roadmap

## Hardware checkpoints

[0.70-QueueIsolation](diagnostics/README.md#070-queueisolation) passed on the 800 MHz iBook G3. Preserve the working 0.40, 0.50, 0.60 and 0.70 stages. Continue to use the private 0.36 capture as the offline reference.

Verify the 0.70 reference files on the G4 before and after staging [0.71](diagnostics/README.md#071-milestoneguard). Test each build offline and plan the next routine iBook checkpoint at 0.80. Keep the root read-only and service callbacks disabled during private port experiments. Follow the [publication schedule](CONTRIBUTING.md) and record the exact build tested on hardware.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
