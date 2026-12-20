# Roadmap

## Next experiment

Reuse the same two ports for 16 consecutive exchanges with different message IDs. Match each reply to its request and check both queues for leftover messages. Keep the read-only root, bounded waits and service guards.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
