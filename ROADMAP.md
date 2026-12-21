# Roadmap

## Hardware checkpoints

[0.36-IdleMember](diagnostics/README.md#036-idlemember) verified one idle demand port on the iBook. Dispatch of queued work remains untested.

Use the verified `/s36` checkpoint as the offline baseline. The next planned iBook check is around 0.40, then roughly every ten versions as appropriate. Keep intermediate experiments on `development` and label simulation results separately until hardware confirms a milestone.

## From the console to a desktop

- Exercise service handling in isolation and document which paths require a writable filesystem.
- Establish a recoverable boot path for testing the system service manager as PID 1.
- Track essential service startup, login and graphics separately. A console pass establishes only the console milestone.
- Document reproducible preparation and recovery steps before expanding hardware testing.

## Later hardware research

Once the New World ROM iBook boots reliably, investigate Old World ROM G3 machines such as the beige Power Macintosh G3 and PowerBook G3 Wallstreet. Study the Mac OS X 10.2.8 Jaguar loader as a possible reference for firmware handoff. Verify boot, kernel and driver requirements per model before making any compatibility claim.
