# Roadmap

## Hardware checkpoints

[0.50-RejoinConfirm](diagnostics/README.md#050-rejoinconfirm) passed on the 800 MHz iBook G3. The combined run verified port isolation, reattachment, ordered delivery and membership after the queue drained. Preserve the working 0.40 and 0.50 stages. The private 0.36 capture remains the reproducible input for the offline bench.

Test each build offline. Plan the next routine iBook checkpoint around 0.60. Keep the root read-only and service callbacks disabled during private port experiments. Follow the [publication schedule](CONTRIBUTING.md) and record the exact build tested on hardware.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
