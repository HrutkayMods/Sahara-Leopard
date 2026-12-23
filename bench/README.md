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

## Replaying the later checkpoints

Replay builds 0.37 through 0.71 and the cumulative builds at 0.79, 0.80, 0.81, 0.90, 0.91, 1.00, 1.01, 1.10, 1.11 and 1.20 plus 1.21 in memory from the verified 0.36 checkpoint. The capture predates these images. Each builder checks its output hash. The replay checks modeled success and failure paths against the [stage table](../diagnostics/README.md#private-queue-checkpoints).

The iBook ran 0.40, 0.50, 0.60 and 0.70. Their recorded PCs were `0x0000a420`, `0x000066a0`, `0x00015858` and `0x000158cc`, respectively. Each reported LR `0x0000a40c`. For 0.70 the model also checks depth before and after removal, zero members after timeout, depth before direct receipt and the final empty queue. The intermediate builds have G4 preparation and offline results only.

Replay compares the 0.71 plan and the cumulative plans through 1.21 with 0.70. The [0.79 suite](../diagnostics/test_childlifecycle79.py) checks the cumulative preparation changes from 0.72 onward using temporary files. Its child lifecycle test starts two short-lived Python processes on the host running the tests. The private capture supplies data only. It cannot confirm G3 service startup.


The 0.80 iBook run also reached `0x000158cc`. The [0.80 suite](../diagnostics/test_childstatus80.py) tests Bash child outputs and statuses separately from the PowerPC model. The tester confirmed both parts on hardware.

The [0.90 suite](../diagnostics/test_childwait90.py) includes the G4 child tests from 0.81 through 0.89 and exercises Bash waits by saved PID. Replay checks that the PowerPC plan still matches 0.70. The [hardware log](../CHANGELOG.md#090-childwait--passed) describes the separate 0.90 iBook observation.

The [1.00 suite](../diagnostics/test_childpipeline100.py) includes the 0.91–0.99 host checks. It tests missing and extra pipeline records, exit statuses and the return to the prompt. The [hardware log](../CHANGELOG.md#100-childpipeline--passed) records both parts of the 1.00 G3 run separately.

The [1.01 relay](../diagnostics/test_childrelay101.py) and [1.10 job tests](../diagnostics/test_childjobjoin110.py) share the existing PowerPC plan. The latter include the intermediate Bash checks from 1.02 to 1.09. They check waits by PID, independent retries and the decision to start a shared follow-up. The [hardware log](../CHANGELOG.md#110-childjobjoin--passed) records the separate G3 run.

The [1.11 suite](../diagnostics/test_childjobmatrix111.py) covers nine pairs of job outcomes. The [1.20 suite](../diagnostics/test_childdualretry120.py) includes the intermediate Bash checks from 1.12 through 1.19. It exercises both wait orders and all four outcomes of retrying two failed groups. The PowerPC plan remains unchanged. See the [hardware log](../CHANGELOG.md#120-childdualretry--passed) for the separate G3 result.

The [1.21 suite](../diagnostics/test_childsharedstatus121.py) checks producer and relay failures inside the shared pipeline. The G4 verified both orders. The [1.26 suite](../diagnostics/test_childfollowgate126.py) covers the dependent job after retry. Neither stage ran on the G3.
