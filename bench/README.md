# Sahara G3 test bench

The collector takes a private snapshot of the 0.36 reference disk for offline diagnostics. The G4 reads 37 named files and verifies the compressed copy on its own Desktop. The 35 pinned hashes cover the supervisor, original launchd, overlays, mount helpers and stage files. The kernel and loader get PPC header checks and new SHA-256 values. The G3 profile comes from earlier hardware records. The live system measurements describe the G4.

Keep captures private. The ZIP contains installed system binaries. Never include it or its extracted contents in a commit, issue or pull request. No native code from a capture is executed by the verifier or simulator.

## Collect on the G4

With the G4 booted from its internal disk and the test volume mounted at `/Volumes/SorbetG3-Test`, run `bash bench/Collect.command` from the repository root on the internal disk. The collector targets Python 2.5, requires no administrator privileges and refuses to overwrite an existing output. The completion line names the verified ZIP on the Desktop.

## Verify and replay on a modern host

Use Python 3 with assertions enabled. From the repository root run

```sh
python3 -B -m unittest discover -s bench
python3 -B bench/verify_capture.py /path/to/Sahara-G3-Capture-036.zip
python3 -B bench/replay.py /path/to/Sahara-G3-Capture-036.zip
```

The verifier checks the member list, sizes, SHA-256 manifest, known file hashes and PPC layout without extracting files. The replay rebuilds 0.31 and 0.33 through 0.36 in memory. Each rebuild must match the corresponding captured file byte for byte.

## Results from the 0.36 reference disk

The G4 collector ran under Python 2.5.1. All 37 files verified and all five rebuilds matched. The simulator read the PPC instructions from each captured diagnostic and reproduced the following [iBook results](../CHANGELOG.md).

| Stage | Modeled path | Recorded and reproduced outcome |
| --- | --- | --- |
| 0.30 | One request and reply in the same process | `0x00007adc` |
| 0.31 | Sixteen exchanges in the same process | `0x00007ae0` |
| 0.32 | Standalone parent and child | PASS, both exited with status zero |
| 0.33 | One rejected request across processes | `0x00007ae4` |
| 0.34 | Sixteen rejected requests across processes | `0x0000a438` |
| 0.35 | Empty demand set | `0x0000a434` |
| 0.36 | One idle demand port | `0x0000a430` |

The 0.30 and 0.31 checks also inject a failed allocation, a stale final reply and a missing worker marker. The 0.32 replay uses the observed child PID as input. The later stages exercise the captured handlers with modeled kernel and library responses. The earlier hardware observations informed these scenarios, so agreement is a regression check. It does not establish that a new path will behave identically on the G3.

The simulator starts at selected diagnostic routines with initialized state. Mach calls, scheduling, memory mappings and imported functions are modeled. It does not boot the kernel, run dyld or emulate a complete iBook. Use hardware to confirm new OS behavior and timing.

## Replaying later builds through 0.53

The same command also builds 0.37 through 0.53 in memory from the verified 0.36 checkpoint. The capture predates these images. The replay uses the pinned output hashes in each builder and runs the modeled success and failure paths. The iBook ran 0.40 and 0.50 in this group. Replay matched the observed stops at `0x0000a420` and `0x000066a0` respectively, with LR `0x0000a40c` in both runs. For 0.50 the model also checks the depth sequence and the final membership query and release. See the [stage table](../diagnostics/README.md#private-queue-checkpoints) for the evidence behind each build.

For 0.51–0.53, replay tests a message sent before the port leaves the set. The offline targets are `0x000066a4`, `0x000066a8` and `0x000066ac`, respectively. The G4 verified the [prepared images](../diagnostics/README.md#queued-messages-after-removal). These builds have no iBook execution result yet.
