# Roadmap

## Hardware checkpoints

[0.40-QueueDrain](diagnostics/README.md#040-queuedrain) is the latest physical iBook pass. Keep `/s40` intact. The private 0.36 capture remains the reproducible input for the offline bench.

[0.41-DetachMember](diagnostics/README.md#041-detachmember) checks that the drained port can leave the demand set after the child exits. It has passed offline tests. The next step is to exercise reuse of the port in isolation.

Test each build offline. Plan the next physical iBook checkpoint around 0.50. Keep the root read-only and service callbacks disabled during the private port experiments. Record the exact build tested on hardware. Follow the [publication schedule](CONTRIBUTING.md) for branch updates.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
