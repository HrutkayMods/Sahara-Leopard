# Diagnostic source

The lab uses a G4 booted from its own disk to prepare copies on a separate FireWire test volume. The shell diagnostics require a read-only root. The 1.70, 2.10 and 2.12 PID 1 trials could write to the spare. The scripts here cover selected stages of that workflow. They cannot create the initial boot environment.

## G3 test folders

Use a lowercase `s` followed by the stage number for test folders from 0.29 onward. Starting with 0.30, name the G3 shell script `c.sh` in the package, installer, verification checks and test instructions.

For the earlier checkpoint tests from 0.30 that replace the shell, use `acc` in the argument check, shell prompt and usage instructions. Keep the explicit confirmation and read-only mount checks. On a verified 1.20 test volume, enter `source /s120/c.sh` and wait for the ready message. Run `s120 check` and record the full output and returning prompt. Only after both match the [expected result](#120-childdualretry), run `s120 acc`. It repeats the checks and replaces the shell for that boot. Stop on any mismatch.

Leave existing installations unchanged. For 0.32 use `source /s32/c.sh` followed by `s32 acc`. For 0.31 use `source /s31/c.sh` followed by `s31 acc`. For 0.29 use `source /s29/checks.sh` followed by `s29 accepted`. For 0.28 use `source /Sahara28/checks.sh`.

## File guide

- `faultmap.py` maps PowerPC addresses against on-disk Mach-O images and an early dyld cache. Its default addresses belong to an earlier library investigation.
- `macho_headers.py` and `baseline.py` validate image layout, entry points, imports and inherited stop addresses.
- `check_overlays.py` verifies the ten control and patched library hashes from stage 0.7.
- `plan_25a.py` lists the address, required input word and replacement word for each edit.
- `prepare_private.py` builds an isolated copy and checks that its only difference from the original 0.25 diagnostic is the restored socket instruction.
- `checks_25a.sh` preserves the iBook shell checks for review. Invoking its test function replaces the shell.

## Lab prerequisites

The 0.25a preparation code expects the exact 0.24-Fast-RO checkpoint and companion library, the stage 0.24 mount helper and its library, and matching original copies of `launchd` and `libbsm`. These are specific to the test volume at `/Volumes/SorbetG3-Test`. The runtime also depends on the 0.7 overlays and 0.8 supervisor. None of those binary inputs are distributed here.

The stage scripts were organized for source review by sharing baseline helpers and giving each edit plan a versioned name. Hardware results describe the original lab builds. Offline tests exercise the public source separately. Keep the input checks intact. A hash mismatch means the plan is unsuitable for that file.

## Reading a result

For the intentional stops through 0.31 and in 0.33 and later, a pass requires the right build, the expected fault PC and exception subcode, raw wait status 4 and a completed supervisor run. An early stop or a different address is useful evidence. Record it before rebooting. The interactive supervisor has no overall timeout. [0.32](#032-crossprocess) instead requires a clean exit and an explicit pass line.

## 0.26-Loop

**Passed on the 800 MHz iBook G3.** This experiment uses the exact 0.25a checkpoint as input. The public source adds [the edit plan](plan_26.py), [the builder](prepare_loop.py) and [the shell checks](checks_26.sh). The 0.25a tools remain available for comparison.

1. Send a 24-byte header with ID `0x5326` to a port created by the diagnostic process.
2. Receive it through the main port set. Check the size, destination port and message ID.
3. Require the next receive on the empty set to time out. Each receive requests 25 ms.
4. Check both worker markers, then stop at the new target.

The iBook reached **`0x00007acc`**. This confirms the private loopback path. Service callbacks and job dispatch remained disabled.

| Fault PC | Interpretation |
| --- | --- |
| `0xa1a4` / `0xa1a8` | Buffer or port prerequisite failed |
| `0xa1ac` | Send error |
| `0xa0b4` | Buffer size changed |
| `0xa1e4` / `0xa24c` | Unexpected receive result |
| `0xa21c` | First receive timed out |
| `0xa2b0` | Unexpected second message |
| `0xa2b4` / `0xa2b8` / `0xa2bc` | Size, port or ID mismatch, respectively |
| `0x7ac0` | Worker marker wait expired |

### Offline validation for 0.26

- All 38 tests in the two repository suites passed, including the read-only mount checks.
- A separate PowerPC simulation exercised four successful scenarios and eleven failure cases against both the lab build plan and the public source. The simulation used modeled Mach results.
- The lab archive passed its integrity check. Its edit plan and shell checks match the public files byte for byte. The published builder uses shared helpers and a versioned plan import.

### G4 preparation and installation · Passed

The G4 verified all ten overlay copies, the 0.25a inputs and the mount helpers. Both preparation and verification matched all 68 edits in [the 0.26 plan](plan_26.py) and reported the same checkpoint SHA-256.

`43f44361e3ba78e3857b8307f838227d7eadf433a26ad15fc0552a1dfa8ce478`

### iBook G3 · Passed

The actual fault PC and exception subcode were both `0x00007acc`. The supervisor reported raw wait status `0x00000004` and finished. See the [hardware log](../CHANGELOG.md) for the complete result.

## 0.27-Route

**Passed on the 800 MHz iBook G3.** The [builder](prepare_route.py) requires the exact G4-verified 0.26 binary above. The [24 edits](plan_27.py) add a handler lookup to the private loopback experiment. The [mount checks](checks_27.sh) continue to require a read-only HFS root and PID 2 under PID 1.

The registration code at `0x8d78` through `0x8d84` associates the port with `0x93a0`. After checking the received header, the diagnostic calculates the slot from the local port name, checks the table pointer and allocation length, and reads the slot. It requires the expected handler address. The callback site at `0xa304` remains disabled. A second receive must time out and both worker markers must be present.

| Fault PC | Interpretation |
| --- | --- |
| `0x00007ad0` | Target for this build. Check for matching subcode, raw wait status 4 and supervisor completion. |
| `0x00007acc` | Earlier 0.26 stop. Check the loaded path. |
| `0x0000a3fc` | Receive flag missing |
| `0x0000a250` | Null table pointer |
| `0x0000a254` | Slot exceeds allocation |
| `0x0000a258` | Empty slot |
| `0x0000a25c` | Unexpected handler address |

The other 0.26 failure stops still apply. The two offline suites passed 42 tests. A separate simulation with modeled Mach responses passed four positive and sixteen negative cases.

### 0.27 G4 preparation and installation · Passed

The G4 verified all ten overlay libraries, the 0.26 inputs and the mount helpers. Preparation and verification each matched all 24 edits in the route plan. Both passes reported the same SHA-256 for the checkpoint executable.

`ab5a1f43b3273ffe8f192e38338f4494c54c75207244ef1a3ac89a38731281b8`

The installer confirmed that the new copies were in place. On the iBook, the fault PC and exception subcode both matched `0x00007ad0`. Raw wait status was `4` and the supervisor finished. See the [hardware log](../CHANGELOG.md#027-route--passed) for register values.

## 0.28-Reply

**Passed on the 800 MHz iBook G3.** The [builder](prepare_reply.py) uses the verified 0.27 executable. The [38 edits](plan_28.py) test the private handler's response to the same deliberately unknown request ID, `0x5326`. The [shell checks](checks_28.sh) require a read-only HFS root and PID 2 under PID 1.

After the lookup, the test checks for a simple request with no reply port. It calls the fixed handler at `0x93a0` directly. Five guards stop the paths for recognized requests. The handler must return false and construct a 36-byte reply with ID `0x538a`, return code `-303` and no destination. The test inspects the reply in memory without sending it. The empty receive timeout and both worker markers are still required.

| Fault PC | Interpretation |
| --- | --- |
| `0x00007ad4` | Target for 0.28. Verify the matching subcode, raw wait status 4 and supervisor completion. |
| `0x00007ad0` | Previous 0.27 target. Verify the loaded path. |
| `0xa3a0`, `0xa3a4` | Request has a reply port or the complex bit set, respectively |
| `0x2090`, `0x6f10`, `0x665c`, `0x93c4`, `0x93f0` | Recognized request path blocked |
| `0xa38c` | Handler unexpectedly accepted the request |
| `0xa390`, `0xa394` | Unexpected reply size or ID, respectively |
| `0xa398`, `0xa39c` | Unexpected return code or destination, respectively |

The two public suites passed 47 tests. A separate lab simulation using the audited PowerPC instructions and modeled Mach responses passed four positive and 24 negative cases. Neither test establishes native behavior on the iBook.

### 0.28 G4 preparation and installation · Passed

The G4 verified all ten overlay libraries, the 0.27 inputs and the mount helpers. Preparation and verification both matched all 38 planned edits. Each pass traced 1,128 addresses and 1,310 call states with the same 25 expected imports. Both passes reported the same SHA-256 for the checkpoint executable.

`427c3f282ecdd3eb6378655edda76dbc960cde71770e492821a60d1ca8b0f383`

The installer confirmed the copies in `/Sahara28`. The iBook reported `0x00007ad4` for both the fault PC and exception subcode, raw wait status `4` and supervisor completion. See the [hardware log](../CHANGELOG.md#028-reply--passed) for the register values.

## 0.29-RoundTrip

**Passed on the 800 MHz iBook G3.** The [builder](prepare_roundtrip.py) reads the verified 0.28 checkpoint from `/Sahara28`. The [51 edits](plan_29.py) extend the rejection test. The [G3 shell checks](checks_29.sh) use the shorter folder name `/s29` and still require a read-only HFS root and PID 2 under PID 1.

1. Receive the original 24-byte request and validate the handler’s error reply in memory as in 0.28.
2. Set the destination to the original private port and send the 36-byte reply. Check its size, local port, ID `0x538a`, code `-303`, null remote port and clear complex bit on receipt.
3. Require the next receive to time out and both worker markers to be present. The same process sends and receives both messages. Recognized service paths remain disabled.

| Fault PC | Interpretation |
| --- | --- |
| `0x00007ad8` | 0.29 target. Verify the matching subcode, wait status 4 and supervisor completion. |
| `0x00007ad4` | Previous target. Check the loaded path. |
| `0xa1ac`, `0xa3bc` | Request or reply send failed, respectively |
| `0xa21c`, `0xa2b0` | Premature timeout or unexpected third message |
| `0xa260`, `0xa264` | Received reply size or destination mismatch |
| `0xa268`, `0xa26c` | Received reply ID or return code mismatch |
| `0xa19c`, `0xa1a0` | Unexpected remote port or complex bit in received reply |

The public suites passed 53 tests. A separate lab simulation with modeled Mach calls passed four positive and 33 negative cases.

### 0.29 G4 preparation and installation · Passed

The G4 verified all ten overlay libraries, the 0.28 inputs and the mount helpers. Preparation and verification each matched all 51 planned edits and traced 1,172 addresses, 1,354 call states and the same 25 expected imports. Both passes reported the same SHA-256 for the checkpoint executable.

`5cb08a30c54c6abed62106f7de8810aca23fc482aa408d6576578ac691ba2574`

The installer confirmed the copies in `/s29`. On the iBook the fault PC and exception subcode both matched `0x00007ad8`. The raw wait status was `4` and the supervisor finished. See the [hardware log](../CHANGELOG.md#029-roundtrip--passed) for register values.

## 0.30-ReplyPort

**Passed on the 800 MHz iBook G3.** The [builder](prepare_replyport.py) requires the verified 0.29 checkpoint from `/s29`. The [31 edits](plan_30.py) test whether the handler can use a return address carried by the request. The [shell script](c_30.sh) installs as `/s30/c.sh` and requires `s30 acc` in the PID 2 shell under the supervisor. The HFS root must remain read-only.

1. Allocate a second private receive right and require a nonzero name distinct from the request port. Send the 24-byte request with the reply port in its local field.
2. Check the received return address and the handler's reply destination against that new port. Require the expected send disposition before sending the handler's 36-byte reply unchanged.
3. Receive directly on the reply port. Check the local port, simple header, size, ID `0x538a` and code `-303`. Return to the request port set for the empty-queue timeout. Both worker checks must still pass.

Both ports belong to the same process. This test leaves recognized service paths disabled.

| Fault PC | Interpretation |
| --- | --- |
| `0x00007adc` | 0.30 target. Check the matching subcode, raw wait status 4 and supervisor completion. |
| `0x00007ad8` | Previous target. Check the loaded path. |
| `0xa090`, `0xa080`, `0xa098` | Allocation failed, buffer failure or null port, or duplicate port name, respectively |
| `0xa3a0`, `0xa39c`, `0xa264` | Wrong port on the received request, generated reply or received reply, respectively |
| `0xa09c` | Handler reply header bits differ from 17 |
| `0xa3bc`, `0xa21c` | Reply send failed or a receive timed out early |

The public suites passed 59 tests. A separate simulation of the audited instructions with modeled Mach calls passed four positive and 39 negative cases.

### 0.30 G4 preparation and installation · Passed

The G4 verified all ten overlay libraries, the 0.29 inputs and the mount helpers. Preparation and verification each matched all 31 planned edits and traced 1,191 addresses, 1,396 call states and the same 25 expected imports. Both passes reported the same SHA-256 for the checkpoint executable.

`ed9d0afd02e917777da9e3b1ef0f8a8fd548373a9573c23fa1fd29209d3f2a90`

The installer confirmed the copies in `/s30`. On the iBook the fault PC and exception subcode both matched `0x00007adc`. The raw wait status was `4` and the supervisor finished. See the [hardware log](../CHANGELOG.md#030-replyport--passed) for register values.

## 0.31-Series

**Passed on the 800 MHz iBook G3.** The [builder](prepare_series.py) requires the verified 0.30 checkpoint in `/s30` and applies [25 edits](plan_31.py) to a copy. The [shell checks](c_31.sh) require a read-only HFS root and PID 2 under the supervisor.

1. Reuse one request port and one separate reply port for 16 exchanges in the same process. Increment the request ID from `0x5326` through `0x5335`. Advance only after validating each reply.
2. Require a 36-byte rejection with code `-303` and the request ID plus 100 (decimal), both before sending the reply and after receiving it. A reply from an earlier exchange has the wrong ID.
3. Require separate 25 ms receive timeouts on the request port set and the reply port, then check both worker markers. Recognized service paths remain disabled.

| Fault PC | Meaning |
| --- | --- |
| `0x00007ae0` | Target. Check for the same exception subcode, raw wait status 4 and supervisor completion. |
| `0x00007adc` | Prior checkpoint. Check the loaded path. |
| `0x0000a024` | Counter exceeded the exclusive limit. |
| `0x0000a2bc` | Request ID mismatch. |
| `0x0000a394` | Generated reply ID mismatch. |
| `0x0000a268` | Delivered reply ID mismatch. |
| `0x0000a21c` | Timeout before all exchanges completed. |
| `0x0000a2b0` | Message received during either final queue check. |

Offline checks traced 1,204 addresses and 1,409 call states with the same 25 imports. An instruction simulation using modeled Mach calls covered four successful paths and 102 failure cases. The [source tests](test_series.py) check the plan, inherited guards and shell commands.

### 0.31 G4 preparation and iBook run

Preparation and verification each traced 1,204 addresses and 1,409 call states. Both produced the same SHA-256 for the 0.31 checkpoint.

`6f2f1689ff3ac0ef9d3332a3371f92d8d7c4cbdb549360a933047788ddffad7a`

The iBook loaded `/s31/launchd-checkpoint`. The actual fault PC and exception subcode matched `0x00007ae0`. The raw wait status was `4` and the supervisor finished. See the [hardware log](../CHANGELOG.md#031-series--passed) for the register values.

## 0.32-CrossProcess

**Passed on the 800 MHz iBook G3.** The [standalone PowerPC diagnostic](build_cross.py) replaces the PID 2 shell for one boot. The 0.8 supervisor remains PID 1. The program uses direct Darwin traps and runs independently of the earlier `launchd` checkpoint. It starts no services.

1. PID 2 creates a private request port, sets its own bootstrap port and forks one child. The child retrieves the inherited send right in its own Mach namespace and allocates a reply port.
2. The child sends a 32-byte request with ID `0x5326`, both process IDs and a send-once reply right. The parent checks the request and replies with ID `0x538a` and the process IDs in reverse order.
3. The child checks its reply and empty queue before exiting. The parent requires a zero wait status for that child and checks the request queue. Each empty-queue receive must time out after a requested 25 ms.

### Observed iBook result

The [shell checks](c_32.sh) require a read-only HFS root and PID 2 under PID 1. Use only the prepared test volume. The iBook recorded the following lines. The child PID may vary on another boot.

```text
Child: reply verified, queue empty
Parent: reaped child PID 0x00000005
Sahara 0.32 PASS - cross-process Mach round trip
Raw wait status: 0x00000000
No exception message captured
Sahara Leopard: supervisor finished
```

A fault, a missing pass line or a nonzero wait status requires investigation. Record the first `FAIL` line and its hexadecimal value along with the final supervisor output.

### Preparation and offline checks

The G4 verified the installed executable and shell script in `/s32`, the 0.31 checkpoint, the mount helpers, all ten compatibility libraries and the 0.8 supervisor. The executable SHA-256 was `70817dc50dc213e1989cc437fdf0f712031107691bd151769eb192e36f08a25c`.

The [offline tests](test_cross.py) rebuild the image in memory, check its digest against the G4 result and simulate the generated instructions with two task namespaces. They cover normal exits, an interrupted wait and 41 failure scenarios. The simulation models Mach traps and port inheritance. The [hardware log](../CHANGELOG.md#032-crossprocess--passed) records the separate iBook run.

## 0.33-Handler

**Passed on the 800 MHz iBook G3.** This stage builds on the 0.31 checkpoint and uses the port inheritance pattern tested in 0.32. A child sends a 24-byte request with ID `0x5326` to the private handler at `0x93a0`. The expected 36-byte reply has ID `0x538a` and result `MIG_BAD_ID` (`-303`). This confirms that the handler can reject an unknown request and reply to a separate process. The iBook stopped at [`0x00007ae4`](../CHANGELOG.md#033-handler--passed).

[Instruction plan](plan_33.py) · [Builder](prepare_handler.py) · [Shell checks](c_33.sh) · [Offline tests](test_handler.py)

## 0.34-HandlerSeries

**Passed on the 800 MHz iBook G3.** Starting from 0.33, one child sends 16 requests with IDs `0x5326` through `0x5335`. Each request supplies a fresh send-once right to the same reply port. Both processes check the rejection code and the corresponding reply ID, from `0x538a` through `0x5399`. The iBook stopped at [`0x0000a438`](../CHANGELOG.md#034-handlerseries--passed).

[Instruction plan](plan_34.py) · [Builder](prepare_handler_series.py) · [Shell checks](c_34.sh) · [Offline tests](test_handler_series.py)

## 0.35-DemandStatus

**Passed on the 800 MHz iBook G3.** The 0.35 copy accepts one internal request, `137001` (`0x21729`). It checks the Mach Interface Generator (MIG) table entry at `0x22434` and calls the selected stub at `0x1f44` directly. The guarded routine at `0xb80c` calls `_mach_port_get_set_status` at `0xb844`. It must see kernel success and zero members before returning. Service callbacks remain disabled.

The client verifies a 36-byte reply with ID `137101` (`0x2178d`) and a zero result. Only the server checks the count. The iBook reached [`0x0000a434`](../CHANGELOG.md#035-demandstatus--passed). Two earlier stops identify problems with the query.

| Stop | Meaning |
| --- | --- |
| `0x0000b884` | The member count was nonzero or the query left the count untouched. |
| `0x0000b888` | The kernel returned an error while reading the port set. |

[Instruction plan](plan_35.py) · [Builder](prepare_demand.py) · [Shell checks](c_35.sh) · [Offline tests](test_demand.py)

## 0.36-IdleMember

**iBook G3 hardware.** The [observed stop](../CHANGELOG.md#036-idlemember--passed) matched the target at `0x0000a430`. Before the fork, PID 2 allocates a private receive right and moves it into the demand set. Request `137001` travels over the existing request port. The new member stays idle.

The handler requires exactly one member with the allocated name. It reads a ten-word receive status, requires a zero message count and releases the four-byte name array before returning success. A snapshot of an empty queue leaves service dispatch untested.

| Stop | Failed check |
| --- | --- |
| `0x0000b790`–`0x0000b798` | Demand set name, receive allocation or insertion |
| `0x0000b79c`–`0x0000b7a4` | Membership query, count or identity |
| `0x0000b7a8`–`0x0000b7b0` | Receive status, length or queue depth |
| `0x0000b7b4` | Release of the member array |

[Instruction plan](plan_36.py) · [Builder](prepare_idle.py) · [Shell checks](c_36.sh) · [Offline tests](test_idle.py)

## Verifying 0.33 through 0.36

In all four runs, the 0.8 supervisor stayed at PID 1. The child had to verify its reply queue was empty and exit with status zero. The parent checked the child status, its own request queue and both worker markers before the deliberate stop. Each empty-queue check requested a 25 ms receive timeout. The supervisor's raw wait status of 4 describes the parent. Match the loaded path, fault PC and exception subcode to the [hardware log](../CHANGELOG.md) for the specific version.

Each builder requires the exact input checkpoint listed below, the matching library, the earlier mount helpers and the original files on the test volume. The repository names the shell checks by version. For example, `c_35.sh` is the source for `/s35/c.sh`. The builders also check a local `expected-08-shell` beside the scripts. This is the patched interactive image from [the supervisor generator](../supervisor/build_shellprobe.py), produced by `gen(False, "patched")[0]`. Its SHA-256 is `4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9`. Generated files stay outside Git.

**G4 preparation.** The preparation and verification passes agreed on the following results. Each trace covered nine system call sites.

| Stage | Input | Changed PPC words | Addresses | Call states | Checkpoint SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| 0.33 | `/s31` | 367 | 1,246 | 1,509 | `81e417dbec379036940714b0d10f05270e7564ac5ffe1a39984170bf3964a43f` |
| 0.34 | `/s33` | 251 | 1,247 | 1,510 | `463bc744848a83a5e0e09162a3dea4d64978285b7a77af07482ac64e08b58b73` |
| 0.35 | `/s34` | 261 | 1,366 | 1,629 | `cff8938feb9b687224ba22a55cf9148cee8c986b8a1dec8fd33b7a3f3ada989a` |
| 0.36 | `/s35` | 146 | 1,468 | 1,733 | `6fe9f2cb9938a0f9ecb74c4501d5ddd9b61138fbb918eac2859cf839ebf43e58` |

**Offline simulation.** The default tests model the handler, kernel and scheduling. In stage order the four suites exercise 6, 24, 24 and 24 success scenarios and 59, 485, 73 and 103 failure scenarios, respectively. To include the guarded handler instructions, run the matching test script with `--baseline` and a local copy of the input checkpoint. For example, from the repository root run

```sh
python3 -B diagnostics/test_idle.py --baseline /path/to/s35/launchd-checkpoint
```

**Offline comparison with prior runs.** The G4 capture passed 35 known file hash checks and two PowerPC header checks. Rebuilding 0.36 from the captured 0.35 input reproduced the installed checkpoint byte for byte. Both the default model and the model using the rebuilt handler passed all 127 scenarios. The project bench reported matching outcomes for 0.30 through 0.36 against the seven existing iBook runs. These comparisons reuse earlier hardware observations. Keep captures and generated images private.


## Private queue checkpoints

Each builder below starts with the exact hardware-tested 0.36 image. For the lab packages, `c_NN.sh` is installed as `/sNN/c.sh`. The generated checkpoints, test drive contents and expected supervisor binary stay private. Run the tests directly for the standalone model or supply a private [capture](../bench/) to include the guarded handler instructions.

| Stage | Evidence | Target PC | Positive cases | Negative runs | Source |
| --- | --- | --- | ---: | ---: | --- |
| 0.37 QueueCycle | G4 install and offline | `0x0000a42c` | 24 | 123 | [Plan](plan_37.py) · [Builder](prepare_queue.py) · [Tests](test_queue.py) · [Shell](c_37.sh) |
| 0.38 QueueOrder | G4 install and offline | `0x0000a428` | 24 | 588 | [Plan](plan_38.py) · [Builder](prepare_order.py) · [Tests](test_order.py) · [Shell](c_38.sh) |
| 0.39 QueueRefill | G4 install and offline | `0x0000a424` | 24 | 692 | [Plan](plan_39.py) · [Builder](prepare_refill.py) · [Tests](test_refill.py) · [Shell](c_39.sh) |
| 0.40 QueueDrain | iBook pass | `0x0000a420` | 36 | 848 | [Plan](plan_40.py) · [Builder](prepare_drain.py) · [Tests](test_drain.py) · [Shell](c_40.sh) |
| 0.41 DetachMember | G4 check and offline | `0x00007a84` | 48 | 888 | [Plan](plan_41.py) · [Builder](prepare_detach.py) · [Tests](test_detach.py) · [Shell](c_41.sh) |
| 0.42 DirectReceive | G4 check and offline | `0x00007504` | 48 | 1,108 | [Plan](plan_42.py) · [Builder](prepare_direct.py) · [Tests](test_direct.py) · [Shell](c_42.sh) |
| 0.43 SetIsolation | G4 check and offline | `0x00007510` | 60 | 1,276 | [Plan](plan_43.py) · [Builder](prepare_isolation.py) · [Tests](test_isolation.py) · [Shell](c_43.sh) |
| 0.44 RejoinSet | G4 check and offline | `0x00007acc` | 72 | 1,368 | [Plan](plan_44.py) · [Builder](prepare_rejoin.py) · [Tests](test_rejoin.py) · [Shell](c_44.sh) |
| 0.45 RejoinDelivery | G4 check and offline | `0x00007ad0` | 84 | 1,596 | [Plan](plan_45.py) · [Builder](prepare_delivery.py) · [Tests](test_delivery.py) · [Shell](c_45.sh) |
| 0.46 RejoinOrder | G4 check and offline | `0x00007cc4` | 96 | 1,700 | [Plan](plan_46.py) · [Builder](prepare_order46.py) · [Tests](test_order46.py) · [Shell](c_46.sh) |
| 0.47 RejoinRefill | G4 check and offline | `0x00007cc8` | 108 | 1,808 | [Plan](plan_47.py) · [Builder](prepare_refill47.py) · [Tests](test_refill47.py) · [Shell](c_47.sh) |
| 0.48 RejoinDepth | G4 check and offline | `0x00007ccc` | 120 | 1,996 | [Plan](plan_48.py) · [Builder](prepare_depth48.py) · [Tests](test_depth48.py) · [Shell](c_48.sh) |
| 0.49 RejoinDrain | G4 check and offline | `0x00007cd0` | 144 | 2,344 | [Plan](plan_49.py) · [Builder](prepare_drain49.py) · [Tests](test_drain49.py) · [Shell](c_49.sh) |
| 0.50 RejoinConfirm | iBook pass | `0x000066a0` | 156 | 2,548 | [Plan](plan_50.py) · [Builder](prepare_confirm50.py) · [Tests](test_confirm50.py) · [Shell](c_50.sh) |
| 0.51 QueuedDetach | G4 check and offline | `0x000066a4` | 180 | 3,080 | [Plan](plan_51.py) · [Builder](prepare_queued51.py) · [Tests](test_queued51.py) · [Shell](c_51.sh) |
| 0.52 DetachDepth | G4 check and offline | `0x000066a8` | 216 | 3,604 | [Plan](plan_52.py) · [Builder](prepare_depth52.py) · [Tests](test_depth52.py) · [Shell](c_52.sh) |
| 0.53 IsolationDepth | G4 check and offline | `0x000066ac` | 228 | 3,788 | [Plan](plan_53.py) · [Builder](prepare_isolation53.py) · [Tests](test_isolation53.py) · [Shell](c_53.sh) |
| 0.54 DirectDepth | G4 check and offline | `0x00009408` | 240 | 3,960 | [Plan](plan_54.py) · [Builder](prepare_directdepth54.py) · [Tests](test_directdepth54.py) · [Shell](c_54.sh) |
| 0.55 DetachConfirm | G4 check and offline | `0x0000b6b0` | 252 | 4,120 | [Plan](plan_55.py) · [Builder](prepare_detachconfirm55.py) · [Tests](test_detachconfirm55.py) · [Shell](c_55.sh) |
| 0.56 SecondRejoin | G4 check and offline | `0x000157d4` | 276 | 4,336 | [Plan](plan_56.py) · [Builder](prepare_secondrejoin56.py) · [Tests](test_secondrejoin56.py) · [Shell](c_56.sh) |
| 0.57 SecondDelivery | G4 check and offline | `0x000157fc` | 300 | 5,180 | [Plan](plan_57.py) · [Builder](prepare_seconddelivery57.py) · [Tests](test_seconddelivery57.py) · [Shell](c_57.sh) |
| 0.58 SecondDepth | G4 check and offline | `0x00015844` | 336 | 5,704 | [Plan](plan_58.py) · [Builder](prepare_seconddepth58.py) · [Tests](test_seconddepth58.py) · [Shell](c_58.sh) |
| 0.59 SecondConfirm | G4 check and offline | `0x00015854` | 360 | 5,908 | [Plan](plan_59.py) · [Builder](prepare_secondconfirm59.py) · [Tests](test_secondconfirm59.py) · [Shell](c_59.sh) |
| 0.60 FinalDepth | iBook pass | `0x00015858` | 372 | 6,088 | [Plan](plan_60.py) · [Builder](prepare_finaldepth60.py) · [Tests](test_finaldepth60.py) · [Shell](c_60.sh) |
| 0.61 PostRelease | G4 check and offline | `0x00015900` | 372 | 6,088 | [Plan](plan_61.py) · [Builder](prepare_postrelease61.py) · [Tests](test_postrelease61.py) · [Shell](c_61.sh) |
| 0.62 CountSentinel | G4 check and offline | `0x00015710` | 372 | 6,216 | [Plan](plan_62.py) · [Builder](prepare_countsentinel62.py) · [Tests](test_countsentinel62.py) · [Shell](c_62.sh) |
| 0.63 StatusWidth | G4 check and offline | `0x00015018` | 372 | 7,768 | [Plan](plan_63.py) · [Builder](prepare_statuswidth63.py) · [Tests](test_statuswidth63.py) · [Shell](c_63.sh) |
| 0.64 QueuedMember | G4 check and offline | `0x00015874` | 396 | 7,980 | [Plan](plan_64.py) · [Builder](prepare_queuedmember64.py) · [Tests](test_queuedmember64.py) · [Shell](c_64.sh) |
| 0.65 PreDetachDepth | G4 check and offline | `0x00015894` | 408 | 8,312 | [Plan](plan_65.py) · [Builder](prepare_predetachdepth65.py) · [Tests](test_predetachdepth65.py) · [Shell](c_65.sh) |
| 0.66 PostDetachDepth | G4 check and offline | `0x000158a4` | 420 | 8,636 | [Plan](plan_66.py) · [Builder](prepare_postdetachdepth66.py) · [Tests](test_postdetachdepth66.py) · [Shell](c_66.sh) |
| 0.67 IsolationMembership | G4 check and offline | `0x000158b4` | 444 | 8,812 | [Plan](plan_67.py) · [Builder](prepare_isolationmembership67.py) · [Tests](test_isolationmembership67.py) · [Shell](c_67.sh) |
| 0.68 PreReceiveDepth | G4 check and offline | `0x000158c8` | 456 | 9,136 | [Plan](plan_68.py) · [Builder](prepare_prereceivedepth68.py) · [Tests](test_prereceivedepth68.py) · [Shell](c_68.sh) |
| 0.69 StageReadback | G4 check and offline | `0x000158c8` | 456 | 9,136 | [Plan](plan_69.py) · [Builder](prepare_stagereadback69.py) · [Tests](test_stagereadback69.py) · [Shell](c_69.sh) · [Readback](verify69.py) |
| 0.70 QueueIsolation | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_70.py) · [Builder](prepare_queueisolation70.py) · [Tests](test_queueisolation70.py) · [Shell](c_70.sh) · [Readback](verify70.py) |
| 0.71 MilestoneGuard | G4 install and offline | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_milestoneguard71.py) · [Tests](test_milestoneguard71.py) · [Shell](c_71.sh) · [Readback](verify71.py) · [Reference](milestone71.py) |
| 0.79 ChildLifecycle | G4 install and offline | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childlifecycle79.py) · [Tests](test_childlifecycle79.py) · [Shell](c_79.sh) · [Readback](verify79.py) |
| 0.80 ChildStatus | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childstatus80.py) · [Tests](test_childstatus80.py) · [Shell](c_80.sh) · [Readback](verify80.py) |
| 0.81 ChildOrder | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childorder81.py) · [Tests](test_childorder81.py) · [Shell](c_81.sh) · [Readback](verify81.py) |
| 0.90 ChildWait | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childwait90.py) · [Tests](test_childwait90.py) · [Shell](c_90.sh) · [Readback](verify90.py) |
| 0.91 ChildStreams | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childstreams91.py) · [Tests](test_childstreams91.py) · [Shell](c_91.sh) · [Readback](verify91.py) |
| 1.00 ChildPipeline | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childpipeline100.py) · [Tests](test_childpipeline100.py) · [Shell](c_100.sh) · [Readback](verify100.py) |
| 1.01 ChildRelay | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childrelay101.py) · [Tests](test_childrelay101.py) · [Shell](c_101.sh) · [Readback](verify101.py) |
| 1.10 ChildJobJoin | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childjobjoin110.py) · [Tests](test_childjobjoin110.py) · [Shell](c_110.sh) · [Readback](verify110.py) |
| 1.11 ChildJobMatrix | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childjobmatrix111.py) · [Tests](test_childjobmatrix111.py) · [Shell](c_111.sh) · [Readback](verify111.py) |
| 1.20 ChildDualRetry | iBook pass | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childdualretry120.py) · [Tests](test_childdualretry120.py) · [Shell](c_120.sh) · [Readback](verify120.py) |
| 1.21 ChildSharedStatus | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childsharedstatus121.py) · [Tests](test_childsharedstatus121.py) · [Shell](c_121.sh) · [Readback](verify121.py) |
| 1.26 ChildFollowGate | G4 verified | `0x000158cc` | 456 | 9,136 | [Plan](plan_71.py) · [Builder](prepare_childfollowgate126.py) · [Tests](test_childfollowgate126.py) · [Shell](c_126.sh) · [Readback](verify126.py) |

The negative runs cover 123 scenarios once for 0.37. Each later stage runs its fault scenarios under two scheduling orders and two port-name patterns. A passing negative run means the diagnostic stopped at the intended error address.

### 0.37-QueueCycle

Send one 24-byte message and receive it through the private set. Require depths 0, 1, 0 and check the member and message header.

### 0.38-QueueOrder

Send two distinct IDs to the same port and check first-in, first-out delivery. Require depths 0, 1, 2, 1, 0.

### 0.39-QueueRefill

Send A and B, receive A, then send C while B waits. Require B before C and depths 0, 1, 2, 1, 2, 1, 0. Reversing B and C must withhold the reply.

### 0.40-QueueDrain

**[Passed on the iBook](../CHANGELOG.md#040-queuedrain--passed).** Repeat the refill, then issue a final receive on the demand set with a 25 ms timeout. Only the exact timeout permits the success reply. A late message stops at `0x7a38` and an unexpected error at `0x7a6c`. The model reached the same PC and LR as the hardware. The exact checkpoint SHA-256 was `2755ea7e8fb729693da1c2538212b1469d5e95de5fc2b9d1d2b09e9d006cf5a8`.

### 0.41-DetachMember

**Offline and G4 preparation passed.** After the child exits cleanly, the parent calls `mach_port_move_member` with the private receive right and a null destination. A fresh `mach_port_get_set_status` must succeed and replace the count sentinel with zero. The parent then checks the original request queue and worker markers. The success target is `0x00007a84`, with LR `0x0000a40c` and status 4.

| Stop | Meaning |
| --- | --- |
| `0x7a78` | Removing the member failed |
| `0x7a7c` | The follow-up membership query failed |
| `0x7a80` | The set still had members or the count was never written |

The 0.41 checkpoint SHA-256 is `785b2047b8d09b7099efb7db4455463ef6e9c2e16fc9a4bcea38d8ae84ea798b`. The model exercises both membership calls, including a simulated successful removal that leaves the port in the set.

### 0.42–0.49 · Reusing one private port

- **0.42–0.43** checked direct delivery to a detached port and verified that its former set timed out while a message waited. A second 0.43 installation refused to overwrite the existing directory. An in-place check matched the generated checkpoint, library and script.
- **0.44–0.45** moved the same receive right back into the set, validated and released the single-member list and received a new token through the set.
- **0.46–0.47** checked delivery order and appended C while B waited behind the first receive.
- **0.48–0.49** checked the message count after refill and then after each remaining delivery. The final receive had to time out.

The earlier G4 installers requested modes `0645`, `0646` and `0647` for the 0.45, 0.46 and 0.47 launch scripts. The last two modes permit writes by other users. The G4 still reported those modes at 0.60, although all three contents matched their packages. Leave those older scripts unused. The 0.48 and later installers request `0644` for their own script. The 0.50 verifier checks all three installed modes.

### 0.50-RejoinConfirm

**[Passed on the iBook G3](../CHANGELOG.md#050-rejoinconfirm--passed).** After the child exits cleanly, the parent exercises the detached port and rejoins it to the original set. It sends A and B, receives A and appends C. It checks depths 2, 1 and 0 around delivery of B and C and requires the exact timeout from a further 25 ms receive.

An empty queue and a missing member can both produce a timeout. The parent therefore reads the set again without moving the port. It clears both output slots before each query, requires exactly one entry bearing the original name and releases the returned array. These checks establish membership at the two sample times. They do not monitor it continuously.

The G4 and offline checkpoint SHA-256 was `c5917a10f3afeea9a4f6504e140733fcee2ca285b5cb3ca1af3f9532b1a5d850`. The hardware PC and exception subcode were both `0x000066a0`, with LR `0x0000a40c` and raw wait status `0x00000004`. The supervisor finished. The earlier 0.49 target `0x00007cd0` cannot identify a 0.50 pass.

| Stop | Meaning |
| --- | --- |
| `0x156dc` | Rejoining the port failed |
| `0x156e0`–`0x156f0` | Membership query, count, array, member name or release failed at either check |
| `0x156f4`–`0x156fc` | Status query, returned length or queue depth failed |
| `0x15650` | Delivery ID missing or out of order |
| `0x15654` | Final receive returned data or an unexpected error |

### Queued messages after removal

**Offline simulation.** In 0.50 the diagnostic removes a port and then sends a message. The next three builds keep that test and also reverse the order after the port rejoins and its queue drains.

- **0.51 QueuedDetach** sends message `0x5343` while the port belongs to the set, then removes the port and checks that the set is empty. A 25 ms receive on the former set must time out. A direct receive on the port must return the expected header, port and ID within 250 ms. A second direct probe must time out.
- **0.52 DetachDepth** samples the queue before and after removal, then again after the direct receive and duplicate probe. The expected counts are **1 → 1 → 0**.
- **0.53 IsolationDepth** adds a sample immediately after the former set times out and before the direct receive. The expected counts are **1 → 1 → 1 → 0**. Simulated loss or duplication during the set probe stopped at `0x000156fc`. Substituting the wrong message ID while keeping the count at one stopped at `0x00007698`. Several checks share the count failure address, so that stop alone cannot identify the sample.

- **0.54 DirectDepth** checks the depth immediately after direct receipt and again after the timeout. The complete removal sequence is 1 → 1 → 1 → 0 → 0.
- **0.55 DetachConfirm** verifies that the set remains empty after the direct drain.
- **0.56 SecondRejoin** returns the original port to its set, verifies it is the only member and releases the returned list.
- **0.57 SecondDelivery** sends message `0x5348`, checks its identity on receipt through the set and probes for a duplicate.
- **0.58 SecondDepth** requires depths 1 → 0 → 0 after the send, receive and timeout.
- **0.59 SecondConfirm** checks the sole member again after the timeout and releases the new list.

**G4 preparation.** Both checks for each stage matched its offline hash. Each installation added only its own stage folder. The G4 verified mode `0644` for each new script and `0755` for the checkpoint and library.

| Build | Checkpoint SHA-256 |
| --- | --- |
| 0.51 | `36cea5cc42da8cc510ffbccf2ee82871349dfd6315e70d8ecca42bba0a2d2e9b` |
| 0.52 | `5d544c80e9fb7892705fd7f3180180d36ceef4f1d6293fa938554c7da10769c1` |
| 0.53 | `8926f3df8efb574b4b5770a800a1db8955b48415a61f0a95a705e290aa9d2808` |
| 0.54 | `659d4bd07a967d0be57cd09c1e57366922e34d311b2bbc84ced1dd9b0dd6b79b` |
| 0.55 | `000eb7fe09f5cbe310fff03b292c871dc68cbc1a54f17b0d07e8359bce43640d` |
| 0.56 | `66d37548c6cca30b320b82f11ae907cb1857a55c7b43464df5ea8d25f3010e87` |
| 0.57 | `26ce64b76edf3950689ab63e698e5d17e8032bbefce925403c4d416797ee0c55` |
| 0.58 | `43d834182ea6a99a68475ffc31d3df91f3b14f5d4c35be0cfb3188593fc38bad` |
| 0.59 | `e84429db69c80659bd09eb40f4e5a92f42c497e9f951f5ce1f752be25728367e` |
| 0.60 | `b0f359aeb7e8a7ecbd8b97050a020ef020dd3c8708bcef56f44707d6c59923c2` |

### 0.60-FinalDepth

**[Passed on the iBook G3](../CHANGELOG.md#060-finaldepth--passed).** The 0.60 build runs the combined sequence above. The earlier 0.51–0.59 builds have G4 preparation and offline evidence only.

The parent samples the queue once more after releasing the last membership list. This extends the second delivery sequence to 1 → 0 → 0 → 0. The final zero rules out a message still waiting at that instant. It cannot exclude later arrivals. The status call, width and count failure stops are `0x156f4`, `0x156f8` and `0x156fc`. The 0.60 count stop alone cannot identify which sample failed.

The observed PC and exception subcode were `0x00015858`, with LR `0x0000a40c` and raw wait status `0x00000004`. The supervisor finished.

### Queue isolation and readback

**G4 preparation.** Stages 0.61 through 0.70 matched the expected checkpoint hashes and all three installed modes. The earlier stages in this group were tested on the G4 and in simulation. Only 0.70 ran on the iBook.

- 0.61 separated count failures after releasing the last member list. 0.62 distinguished the unchanged sentinel from other nonzero counts. 0.63 separated short and long status replies.
- 0.64 checked the sole member while a message was waiting. 0.65 and 0.66 sampled queue depth immediately before and after removing the port.
- 0.67 checked the old set for zero members after timeout. 0.68 sampled depth again just before direct receipt. A count of one still requires an ID check to detect a replacement message.
- 0.69 retained the 0.68 image and added post-sync checks for file contents, modes, overlays and the supervisor. Public tests use a synthetic supervisor fixture. The real reference stays private.

| Version | Checkpoint SHA-256 |
| --- | --- |
| 0.61 | `9fd5fe193da33668c3c0abe8e8ebc0dab275c698cba6b9998c7d759434c1f21d` |
| 0.62 | `e496cd974c1be3ee0677fb1516863914bd78013810ac69e75165418c13ac0718` |
| 0.63 | `46199dc65664421e945be42c6ea60b90a8ee73eccd3ab72a0576c8e08dea3c63` |
| 0.64 | `d896df12b9cd181759a7aac72b64c715f1377e87c678b0032b6d8e7bbce722c0` |
| 0.65 | `ffec0b9a1565db7505a38388e4d3908df053c7d6b49152c78b1641915cd4147e` |
| 0.66 | `791f4db9626af357abf543fe31a3f016745d2e673f21c3f7c2baf0f1a5f5c76c` |
| 0.67 | `7ab7a2d6489767b113f5a8168678e4a638edd13d0a0983bf1271bb5f1d0f8908` |
| 0.68 | `1779aac76bee5eb58e3e6e0b76c9361586fdb0db0f0c4f6f5ac055d765b9fc6b` |
| 0.69 | `1779aac76bee5eb58e3e6e0b76c9361586fdb0db0f0c4f6f5ac055d765b9fc6b` |
| 0.70 | `d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081` |
| 0.71 | `d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081` |

### 0.70-QueueIsolation

**[Passed on the iBook G3](../CHANGELOG.md#070-queueisolation--passed).** The G3 loaded `/s70/launchd-checkpoint`. Its PC and exception subcode were `0x000158cc`, LR was `0x0000a40c` and raw wait status was `4`. The supervisor finished. Status 4 alone cannot identify the success stop.

The parent checks that message `0x5343` remains queued as the port leaves its set. The former set must time out, the membership query must return zero and the port must deliver the expected message directly. The duplicate probe must time out. After the second rejoin the test checks delivery of `0x5348` and the final zero depth.

**Offline simulation.** The 0.70 plan checks 979 PowerPC words against 0.36 and changes 503. The only two words differing from 0.69 select and mark the new success stop. The earlier stop at `0x158c8` is unreachable. Queue samples describe individual instants.

### 0.71-MilestoneGuard

**G4 preparation passed.** [The reference check](milestone71.py) verified all three 0.70 files before and after staging 0.71. The standalone and capture-backed suites passed 38 tests each.

### G4 preparation through 0.79

All nine G4 reports matched the expected hashes and file modes. The G4 read back each installed copy after sync. Every checkpoint retained the [0.70 diagnostic](#070-queueisolation) and its modeled stop at `0x000158cc`. The iBook ran this diagnostic in 0.70 and again in 0.80.

| Stage | What the G4 checked | Offline tests per suite |
| --- | --- | ---: |
| 0.71 MilestoneGuard | [0.70 reference hashes and modes](milestone71.py) before and after staging | 38 |
| 0.72 MountReadback | [Mount helper and library](mountcheck72.py) hashes and helper execute permission | 39 |
| 0.73 SourceReadback | [Both 0.36 inputs and both original system files](sourcecheck73.py) before and after sync | 40 |
| 0.74 StageLayout | [Stage directory](verify79.py) empty before copying, then exactly three regular files with one link each | 41 |
| 0.75 VolumeGuard | [Same local HFS device](volume75.py) at seven points in each fresh install | 42 |
| 0.76 ReportGuard | [Expected results in order](report79.py) before the final success message | 43 |
| 0.77 CopyGuard | [Source, destination and prior copies](verify79.py) before each write | 44 |
| 0.78 ExclusiveCopy | [Exclusive creation](install_childlifecycle.sh) of all three files with a hash check before writing | 45 |
| 0.79 ChildLifecycle | [Python child readiness, release and exit status](child79.py) on the G4 | 46 |

The [0.79 builder](prepare_childlifecycle79.py) and [tests](test_childlifecycle79.py) reuse the [unchanged plan](plan_71.py). The source here shows the cumulative checks through 0.79. The [stage wrapper](stage79.sh) and [installer](install_childlifecycle.sh) depend on the private lab volume, generated supervisor reference and original inputs described above. The installer uses administrator privileges. The [launcher source](c_79.sh) corresponds to `/s79/c.sh` on the test disk.

**Offline checks.** Each model run covered 456 positive cases and 2,284 fault scenarios under four combinations of scheduling and port names. To run the standalone suite from the repository root, use `python3 -B diagnostics/test_childlifecycle79.py`. The [bench](../bench/) describes capture replay. Neither run boots the iBook.

**G4 process result.** Two Python children signaled readiness over pipes. The parent released each child, waited for it and collected the expected exit status, first 0 and then 7. The test registers no service jobs. The G3 boot configuration still uses the Sahara supervisor as PID 1.

### 0.80-ChildStatus

**[Passed on the iBook G3](../CHANGELOG.md#080-childstatus--passed).** The [shell wrapper](c_80.sh) checks PID 2, parent PID 1 and a read-only HFS root. It runs two Bash command substitutions and checks both tokens and exit codes. A returns 0 and B deliberately returns 7. A mismatch stops the run before shell replacement. The child check alone is insufficient. The checkpoint must also reach PC and subcode `0x000158cc` with raw wait status 4 and supervisor completion.

The [G4 wrapper](stage80.sh) and [installer](install_childstatus.sh) verified the existing supervisor and installed only the three stage files. The [report checker](report80.py) requires the expected results in order. The 0.80 checkpoint and library retain the 0.70 hashes. The new script has SHA-256 `9c67b02e7377832221eb52195c5efcfe2a4873d76e48d12f81aaadf4344d9dd1`.

The G4 Python test and G3 Bash test use different parents and different child protocols. Neither registers a service. The offline suites simulate Mach and library behavior.

### 0.81-ChildOrder

The [0.81 stage](stage81.sh) and the eight subsequent G4 preparations passed. Each report included the earlier checks. The [0.90 installer](install_childwait.sh) runs the complete series as the G4 user. The Python tests cover host process behavior and do not register system services.

| G4 stage | Verified observation |
| --- | --- |
| [0.81](child81.py) | A answered after the parent collected B’s exit status. |
| [0.82](child82.py) | Replacement C started after B exited and A still answered. |
| [0.83](child83.py) | Success stopped retries and a second failure reached the retry limit. |
| [0.84](child84.py) | The parent matched statuses in both release orders. |
| [0.85](child85.py) | Both pipes were ready together and the statuses matched in both trials. |
| [0.86](child86.py) | The parent saw EOF while each child was still alive. |
| [0.87](child87.py) | A kept a shared pipe open and replied after B exited. |
| [0.88](child88.py) | The parent verified 256 KiB from each child before collecting statuses. |
| [0.89](child89.py) | B’s buffered data survived replacement. Both streams matched through EOF in either read order. |

### 0.90-ChildWait

The [G4 check](child90.py) verifies the hash of [c_90.sh](c_90.sh) before running only its child checks. The [report](report90.py) confirmed two tokens and three waits by saved PID. Bash starts A and B, collects B’s status 7, starts C and collects C=3 then A=0. The two nonzero codes are intentional. The order of collection does not establish the order in which the children actually exited.

On the iBook the PASS line scrolled away. The verified script checks the read-only root, tokens and waits before printing the handoff seen in the photo. This supports an inferred pass for the Bash check. The photographed PID 2 checkpoint reached the same deliberate stop as 0.80. See the [hardware log](../CHANGELOG.md#090-childwait--passed) for the observed values. Sahara retained PID 1.

The [offline suite](test_childwait90.py) checks PID selection, incorrect statuses, unexpected output and the PowerPC model. The public sources use versioned script names. Keep the private supervisor reference and local inputs outside version control.

### 0.91-ChildStreams

The G4 verified all nine preparations. The [1.00 installer](install_childpipeline.sh) repeats the Python checks under the logged-in account. Each stage kept the PowerPC checkpoint unchanged.

| G4 stage | Verified observation |
| --- | --- |
| [0.91](child91.py) | The parent read 128 KiB each from stdout and stderr in both write orders. |
| [0.92](child92.py) | The parent acknowledged 32 pairs of records with either stream starting first. |
| [0.93](child93.py) | A child replied on one stream after closing the other. |
| [0.94](child94.py) | Closing input after 128 KiB triggered both replies. |
| [0.95](child95.py) | Both reply streams started before input finished. |
| [0.96](child96.py) | An early input close produced EPIPE, and both replies completed. |
| [0.97](child97.py) | A answered while B’s output was still pending. |
| [0.98](child98.py) | Two children sent 32 rounds across four pipes in both launch orders. |
| [0.99](child99.py) | The parent replaced one child after 16 rounds. Both survivor choices completed the remaining 16 rounds. |

### 1.00-ChildPipeline

**G4 preparation.** The [host test](waitcheck100.py) checks the exact Bash script before exercising its child functions. The [stage wrapper](stage100.sh) verified all three installed files and the supervisor after sync.

**iBook G3.** The [shell](c_100.sh) checked each label, sequence number and end of input. Bash saved both `PIPESTATUS` values immediately. The first photograph shows these results followed by the prompt.

```text
S100 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.
Check complete. Shell retained.
SaharaG3#
```

X and Y each carried 32 records. The final two fields give producer and consumer exit codes. The second photograph shows the [planned stop](../CHANGELOG.md#100-childpipeline--passed) at PID 2. The supervisor stayed at PID 1. The test started no system services.

**Offline testing.** The [suite](test_childpipeline100.py) checks both exit codes, rejects damaged streams and simulates the two shell commands with a mock checkpoint. The PowerPC model uses the existing plan. The public sources omit the private supervisor reference and generated files.

### 1.01-ChildRelay

**G4 preparation.** The [relay](c_101.sh) checked and relabeled 32 records. The G4 confirmed statuses `0/0/0` and `0/7/0`. The [1.10 script](c_110.sh) includes the following intermediate checks. Each passed on the G4. The 1.03 report verified an existing installation.

| Stage | What the G4 checked |
| --- | --- |
| 1.02 ChildPipefail | The last stage returned 0. With `pipefail` enabled, the pipeline returned 7 or 3 according to the last failing stage. |
| 1.03 ChildJobs | Bash collected both jobs by PID in either order. |
| 1.04 ChildJobReplace | Replacing one job preserved the other job’s result. |
| 1.05 ChildJobLimit | Only a 7 allowed a single retry. |
| 1.06 ChildJobPair | Each job used its own retry allowance. |
| 1.07 ChildJobGate | A dependent job ran only after two successes. |
| 1.08 ChildJobChain | A failed prerequisite blocked both later jobs. The middle job could retry once. |
| 1.09 ChildJobFinal | The final job recovered, reached its retry limit or stopped on 3. |

### 1.10-ChildJobJoin

**G4 preparation.** The [host check](waitcheck110.py) verified the Bash script. After sync the [installer](install_childjobjoin.sh) verified the script, checkpoint and library. The PowerPC checkpoint stayed unchanged.

**iBook G3.** The first screen showed a read-only root and the following output.

```text
S110 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.
Relay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3.
Jobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7.
Limit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2.
Follow-up run,run,run,skip,skip,run,skip.
Chain direct,recovered,limited,blocked.
Final 7/0 7/7 3/skip.
S110 JOIN: 0/0/run 7/0/skip 0/3/skip.
Check complete. Shell retained.
SaharaG3#
```

The last three entries show the left status, right status and follow-up decision. The parent waited for both jobs, even when the right job stopped on 3. A separate run reached the [planned diagnostic stop](../CHANGELOG.md#110-childjobjoin--passed) at PID 2.

**Offline simulation.** The [tests](test_childjobjoin110.py) check the saved PIDs, wait order and follow-up decision. The private capture supplies data for the PowerPC model. The public tree omits the private supervisor reference and generated files.

### 1.11-ChildJobMatrix

**G4 preparation.** The [nine job pairs](c_111.sh) produced one shared run and eight skips. The G4 verified fresh installations through 1.20, including file hashes and modes after sync. The [1.20 script](c_120.sh) includes the intervening tests.

| G4 version | Observed behavior |
| --- | --- |
| 1.12 | Three pairs with incomplete or extra output were rejected. A clean pair ran. |
| 1.13 | Sender failure on either or both sides blocked the follow-up. |
| 1.14 | Receiver and combined failures blocked seven cases. One passed. |
| 1.15 | Each wait order blocked 15 follow-ups and allowed one. |
| 1.16 | An independent job returned 9 or 11 after the parent handled the other jobs. |
| 1.17 | Only the successful group ran its follow-up, in both wait orders. |
| 1.18 | One shared job ran and three were skipped per order. |
| 1.19 | Retrying A or B alone gave two shared runs and two skips per group. |

### 1.20-ChildDualRetry

**G4 preparation.** The [host check](waitcheck120.py) and [readback](verify120.py) passed. Both groups first rejected their jobs. The parent waited for both exits before retrying, then reversed the order in which it collected results. Each order covered both groups recovering, A alone, B alone and neither.

**iBook G3.** The read-only root check passed. These lines completed the first run.

```text
S120 GROUPS: AB and BA 80/0 then 0/80.
S120 BARRIER: AB and BA each ran 1, skipped 3.
S120 RETRY: A=2/2 B=2/2 (run/skip).
S120 DUAL: AB-BA=1/3 BA-AB=1/3 (run/skip).
Check complete. Shell retained.
SaharaG3#
```

The shared job ran only after both groups recovered. The second run reached the [planned stop](../CHANGELOG.md#120-childdualretry--passed) at PID 2.

**Offline simulation.** The [tests](test_childdualretry120.py) verify both rounds by PID. The unchanged PowerPC model covers 456 positive scenarios and 2,284 negative scenarios across 9,136 fault combinations.

### 1.21-ChildSharedStatus

**G4 verified.** In both wait orders, the [shared pipeline](c_121.sh) returned `0,7,3,3` for success, producer failure, relay failure and both failures.

### 1.26-ChildFollowGate

**G4 verified.** The [cumulative script](c_126.sh) includes the intervening retry and follow-up checks. Job C returned zero after B recovered. It skipped the other two cases in each wait order. The [offline test](test_childfollowgate126.py) now changes whole assignment lines in the rejection case to avoid unrelated matches. The tested shell script is unchanged.

### 1.30 ConsoleHandoff

The spare used a standalone console program in place of the usual supervisor. [Inspection and console source](startup130.py) covers the earlier cache checks and reconstructs the trial image in memory. It includes no disk switch or installer. The [inspection tests](test_startup130.py) use fixtures. The [console model](test_console130.py) checks PID, single-user arguments, console setup, the request and returned errors.

The first marker confirms Sahara was PID 1. The second precedes the request for `/sbin/launchd.original`. The [hardware observation](../CHANGELOG.md#130-consolehandoff) ends with a CPU subtype error. The loader message names no image. The original executable is the leading explanation because [dyld-97.1 checks its header](https://github.com/apple-oss-distributions/dyld/blob/dyld-97.1/src/dyld.cpp#L1483-L1493) [before linking](https://github.com/apple-oss-distributions/dyld/blob/dyld-97.1/src/dyld.cpp#L2862-L2883). The onset of the older 0.79A silence remains unknown.

### 1.31 SubtypeCheck

**G4 verified.** The [reader](startup131.py) requires the restored lab spare. It verifies the original, loader and earlier guarded checkpoint, then reads candidate tool headers. It never starts a program from the spare. The [tests](test_startup131.py) cover mismatched headers, changed dependencies, links and trial leftovers.

The [PowerPC 750 row](https://github.com/apple-oss-distributions/dyld/blob/dyld-97.1/src/dyld.cpp#L1294-L1302) lists subtypes 9 and 0. The original (10) was excluded and the checkpoint (0) was listed in this model. The offline PPC32 comparison found 3,753 differing bytes beyond the fixed header, including non-code data. A listed subtype alone cannot establish that the instructions or dependencies will work.

### 1.40 ConsoleCompare

The [cumulative reader](startup140.py) includes the checks developed in 1.31–1.39. The [wrapper](stage140.sh) saves a report on the G4. It requires the restored FireWire lab spare and reads its files without running them. The [tests](test_startup140.py) use synthetic inputs for the inventory and PowerPC path models.

On the G3, the existing supervisor remained at PID 1. After checking the shell identity and read-only root, the tester ran a new Bash process with its built-in echo, then the external echo executable. The [results](../CHANGELOG.md#140-consolecompare) record each marker and shell status separately. This comparison involved no checkpoint replacement or boot-file switch.

### 1.41 SubtypePair

**G4 verified.** Both markers returned 41 without diagnostics. The [builder](pair141.py) constructs two original thin PPC32 marker programs, one for subtype 0 and one for 10. Both request dyld and libSystem. The builder verifies that only the low byte of the subtype field differs. It runs them individually in a temporary directory at the same path with a minimal environment, then removes them. It never modifies a system executable.

The [wrapper](stage141.sh) runs on the internal Leopard G4 Desktop as an ordinary user with the test drives disconnected. Each program must print `S141 marker`, return 41 and produce no diagnostic. Stop on any mismatch. The [offline tests](test_pair141.py) check structure, simulate marker output and exercise cleanup. They cannot establish that the native loader accepts either image.

### 1.42–1.45 Loader comparisons

Each version directory contains the G4 staging source, its tests and the matching G3 `c.sh`. Keep these files together. The scripts depend on the restored FireWire lab spare, existing local libraries and earlier diagnostics. Use the spare alone with the working SSD disconnected. Stop if the device, file or mount checks disagree. Never substitute a different volume.

- [1.42](s142/) repeats the G4 subtype pair on the G3, with the subtype 0 marker as the opening and closing control.
- [1.43](s143/) changes the library path for one child. [1.44](s144/) tests both subtypes under both path settings.
- [1.45](s145/) requests the same three direct libraries as the local Apple executable. The successful child used the existing 0.79 libbsm and compatibility libraries. See the [hardware log](../CHANGELOG.md#142145-g3-loader-tests) for the two distinct loader diagnostics.

### 1.46A–1.47 Static checks

The corrected [name reader](s146/) and [binding reader](s147/) inspect local files on the G4. The second checks reference types and provider versions. Counts of pointers and relocations can overlap. Neither reader starts Apple code from the spare.

### 1.48–1.49 Import slots and calls

[1.48](s148/) builds two standalone project markers from the local list of imported names and providers. One checks six slots and one checks all 212 as non-lazy pointers. [1.49](s149/) repeats the full check before calling `getpid` or `strlen`. Status 41 alone is insufficient. The wrapper also checks each marker and the four expected library load lines.

### 1.50 HeapCalls

The [builder](s150/stage150.py) verifies the 1.49 controls before adding only the new test directory. The [wrapper](s150/c.sh) runs the 1.49 length control, a zero-fill check, a copy check and the length control again. The [G3 run](../CHANGELOG.md#150-heapcalls) passed. These children do not replace the supervisor or start services.

Run `python3 -B -m unittest discover -s diagnostics -p test_loader_series.py` from the repository root for the offline suites from 1.42 onward. The tests use synthetic files and stand-ins. The builders require local inputs that are excluded from the repository.

### 1.51 QueueCheck

The [queue probes](s151/) passed on the iBook. They check queue creation and an empty poll. [1.52](s152/) adds a write filter. [1.53](s153/) tests read readiness while draining a pipe. [1.54](s154/), [1.55](s155/) and [1.56](s156/) check EOF before and after reads. [1.57](s157/), [1.58](s158/) and [1.59](s159/) exercise refills, appends and consecutive writes. See the [G3 observations](../CHANGELOG.md#pipe-behavior-on-the-ibook-g3).

### 1.60 PipePair

The [1.60 builder](s160/stage160.py) verifies the earlier diagnostics and creates only the new test folder on the lab spare. Keep the working SSD disconnected. From 1.56 onward, confirm the spare in Disk Utility before answering `y` on the G4. Answer `n` or press Return to cancel. Wait for the matching G4 READY message without errors before ejecting the spare for the G3.

On the prepared G3, source `/s160/c.sh` and run `s160 c` once. The longer `s160 check` also works. These pipe tests retain the shell and have no `acc` step. The [wrapper](s160/c.sh) verifies the PID 2 shell under PID 1 and the read-only HFS root with devfs. A and A2 repeat the 1.59 open control. B and C register both readers, then fill and drain one pipe at a time in opposite orders. [Both orders passed](../CHANGELOG.md#160-pipepair).

Each run requires status 41, an exact marker line and all four expected library paths. A failed first control stops the test. If B fails, the wrapper skips C and repeats the control. Record the final output and stop on any mismatch.

### 1.61 PipeBoth

The [PipeBoth probes](s161/) passed on the physical iBook. Both readers appeared in the same poll. Draining either one left only the other reader. See [1.62 through 1.69](../CHANGELOG.md#pipe-and-initializer-checks-through-169) for the remaining pipe and initializer results. The G3 shell command for these stages is `sNNN c` after sourcing the corresponding `/sNNN/c.sh`.

### 1.70 PID1Trial

**Historical lab trial. The test iBook rebooted.** Read the [hardware result](../CHANGELOG.md#170-pid1trial) and [recovery procedure](s170/RECOVERY.txt) before reviewing the [switch script](s170/stage170p.sh). Arming replaces the active startup program on the lab spare until a manual G4 restore. It requires the earlier lab files and a dedicated, expendable FireWire volume. Keep the working SSD disconnected. Never run this trial on a production volume.

The diagnostic shell is unavailable during the trial. There is no `s170 c` step. The G4 restored the prior supervisor after the recorded run. The [console tests](s170/test_console170p.py) and [switch tests](s170/test_switch170p.py) use a model and temporary files on a development host.

### 1.71 StartupDeps

The [G4 inventory](s171/) completed on the restored spare. The [hardware log](../CHANGELOG.md#startup-dependencies-and-child-controls) covers the dependency and initializer models through 1.77, then the 1.78 and 1.79 child controls. A static model cannot identify which executable reported the 1.70 error.

### 1.80 CtlLibraries

[1.80](s180/) records the original library failures. [1.81](s181/) generates test copies from local inputs. The later diagnostics use synthetic executables with selected imports from the local launchctl. Their markers demonstrate the specific operations listed in the [hardware log](../CHANGELOG.md#from-library-loading-to-the-build-string). No full bootstrap is attempted.

### 1.90 ICUBuild

The [G4 verifier](s190/stage190.py) checks the original probes and private copies, including the expected [1.89 ICU](s189/stage189.py) bytes. The [G3 wrapper](s190/c.sh) brackets three 1.85 children with two 1.84 UTF-8 controls. It compares the build string with a separately read XML reference when available. The [iBook result](../CHANGELOG.md#190-icubuild) includes a successful comparison.

These stages require the restored lab spare with its earlier diagnostic folders intact. Keep the primary SSD disconnected. Host tests use temporary files, simulated children and synthetic images. The G4 checks local originals. Neither the software from the spare nor hardware reports are included here.

### 1.91 PlistRoundTrip

**[Passed on the iBook G3](../CHANGELOG.md#191-plistroundtrip).** The [builder](s191/stage191.py) requires an XML build reference on the spare. Three children used the private 1.89 ICU and verified nonempty XML data, the parsed dictionary type and the build string from that dictionary. The [wrapper](s191/c.sh) required an exact build match. The [offline suite](s191/test_stage191.py) includes every single missing slot across the three 183-slot tables.

Use the private package instructions on the lab machines. After G4 verification and safe ejection, boot the spare on the iBook. Source `/s191/c.sh` at the retained prompt and run `s191 c` once. Record the END or first STOP and any fault information. Leave the supervisor in place.

### 1.92 through 1.99 · Property lists

[PlistFile](s192/) reads the system plist by file URL. [PlistBytes](s193/) also compares its contents with a G4 reference. The later probes use that check as a control. [PlistArgs](s194/), [PlistFields](s195/) and [PlistWalk](s196/) cover strings, typed settings and dictionary callbacks. The s195 folder contains the 1.95A G4 compatibility fix. [PlistJob](s197/) and [PlistCombined](s198/) build up to a five-field sample. [PlistJobRoundTrip](s199/) verifies the same fields after XML serialization and parsing. See the [hardware log](../CHANGELOG.md#from-system-files-to-a-sample-job) for results and preparation stops.

### 2.00 LaunchData

**[Passed on the iBook G3](../CHANGELOG.md#200-launchdata).** The [builder](s200/stage200.py) checks the preceding probes and prepares three local tests. The [wrapper](s200/c.sh) runs the 1.93 file control before and after the dictionary, string and lookup tests. The lookup must recover the inserted object and the original label bytes. The sample stays in the diagnostic folder. No service manager is contacted.

### 2.01 LaunchArray

[2.01 through 2.08](../CHANGELOG.md#local-launch-data-tests) exercised local arrays, a nested job, typed settings, copies, edits, iteration and field removal. The 1.93 build check ran before and after the sample probes.

### 2.09 StartupPreflight

The [G4 check](s209/) verified the restored supervisor and the reference inputs before the 2.10 trial. It only reads the spare.

### 2.10 PID1Trial

The [startup trial](s210/) uses a modified local copy of Apple’s launchd and a diagnostic child. See the [hardware result](../CHANGELOG.md#210-pid1trial) and [G4 recovery instructions](s210/RECOVERY.txt). Only use an expendable spare with an independent backup. The trial persists until restored. The child waits intentionally after reporting whether its arguments match.

### 2.11 BootstrapArgs

The [G4 decoder](s211/) predicts the argument list from the PowerPC caller on the restored spare. See the [runtime check](../CHANGELOG.md#212-pid1args) for the actual arguments.

### 2.12 PID1Args

The [trial](s212/) uses a diagnostic child to print the arguments received from PID 1. The switch persists until manual restoration. Review [recovery](s212/RECOVERY.txt) first. Use only a spare with a separate backup.

### 2.13 through 2.16A

[Preflight](s213/), [help](s214/), [the bootstrap map](s215/) and [the revised System path reader](s216/) separate the helper’s observed behavior from possible paths in the executable. Folder s216 holds revision A. The G4 readers inspect local files and the iBook test asks for help only.

### 2.17 through 2.20

[ShellChild](s217/), [BootstrapUsage](s218/), [ShellReturn](s219/) and [ShellWait](s220/) use the private helper with the Sahara supervisor still at PID 1. The expected usage status is 1 and the help status is 0. See the [wait results](../CHANGELOG.md#220-shellwait). A successful help or usage check establishes no service startup.

### 2.21 ShellEOF

[ShellEOF](s221/) compared each shell's exit trap and the parent's wait record. [Both matched on the G3](../CHANGELOG.md#221-shelleof).

### 2.30 ShellBatch

The [cumulative package source](s230/) starts from the restored 2.21 spare. It includes [2.22](s222/) recovery, the 2.23 through 2.26 PowerPC branch model and the 2.27 through 2.29 shell sequences. The stage checks an existing 2.22 folder if present. No intermediate installation is needed.

The G4 reader models the code between 0x8094 and 0x8128 with synthetic fork and wait results. It stops before executing the child or the zero-exit continuation. The G3 uses the existing private helper for help and missing-session usage. No session name is supplied. See [the eight results](../CHANGELOG.md#230-shellbatch).

### 2.40 PhotoWait

[PhotoWait](s240/) adds a pause after at most 46 diagnostic rows, including allowances for kernel messages. Photograph the screen and press Return to continue. The retry cases cover immediate success, recovery on a second child and the two-child limit. See the [hardware results](../CHANGELOG.md#240-photowait).

### 2.50 ShellBridge

[ShellBridge](s250/) compares each first child's exit status with the parent wait result, then runs help in a separate child. The three cases cover a small nonzero exit, the upper byte value and the build control. See the [hardware results](../CHANGELOG.md#250-shellbridge).

### 2.60 ShellHandoff

[ShellHandoff](s260/) checks PID and parent continuity when a child replaces itself using exec. The replacement shell receives a fixed command. The G4 writes a short static analysis summary to the spare so the first iBook photo records the modeled paths alongside the live tests. See the [hardware results and model limits](../CHANGELOG.md#260-shellhandoff).

### 2.70 ShellInput

[ShellInput](s270/) feeds fixed commands through a pipe after shell replacement. The parent checks PID continuity, helper output and wait status.

### 2.80 CloneCheck

[CloneCheck](s280/) checks the prepared volume against the prior scripts and G4 map. The iBook tests exercise environment, directory and mask inheritance.

### 2.90 ShellPath

[ShellPath](s290/) adds register tracing to the G4 model and checks argument and input handling on the iBook.

### 3.0.0 ShellRelay

[ShellRelay](s300/) checks the previous three maps and adds a second analysis of the instructions leading to the candidate shell call. The G3 combines input restoration and process inheritance with the build control, missing-session usage and help. See the [29 hardware checks](../CHANGELOG.md#300-shellrelay).

### 3.1.0 ShellGate

[ShellGate](s310/) checks when a diagnostic shell may proceed to the build control after at most one retry.

### 3.2.0 ShellParent

[ShellParent](s320/) collects two child results under one parent. The G4 analysis checks which vector sites are required for a modeled return from `0x3e98`.

### 3.3.0 ScalarCheck

[ScalarCheck](s330/) examines the instructions between the two vector sites on the G4. The G3 uses only Bash data to compare modeled scalar stores with independent byte buffers. See the [hardware log](../CHANGELOG.md#330-scalarcheck).

### 3.4.0 through 3.6.0

[StackWindow](s340/) models stack alignment and the separate word store. [ScalarProbe](s350/) introduces a standalone PPC32 child. Its first hardware run stopped with status 47. [EntryStack](s351/) measures its own entry offset and separates alignment from the store checks. Keep the earlier folders in place for verification.

[FramePair](s360/) compares fixed and rounded addresses inside one frame with both store orders for the rounded case. The G4 generates this child from source and verifies earlier programs. The G3 short run covers 12 recent checks and two build controls. After staging on the prepared test disk, use the Sahara shell.

```sh
source /s360/c.sh
s360 c
```

Use `s360 full` for the optional 47-check regression suite. See the [hardware results and limits](../CHANGELOG.md#360-framepair).

### 3.7.0 through 3.9.0

Run the cumulative stages in order on the prepared spare. Each adds a separate directory and leaves the boot files in place. The G3 runs under the Sahara supervisor with the root mounted read-only. Photograph each PHOTO prompt and press Return to continue. Capture the final result after the shell prompt returns.

[ScalarLane](s370/) and [CallFrame](s380/) exercise scalar stores and register restoration. [RecoveryCheck](s390/) adds a separate supervisor copy and checks the trial paths. Keep the private G4 recovery copy and a separate disk backup. The copy of the supervisor alone cannot recover a disk. The three short G3 runs each matched 14 checks.

### 4.0.0 BootHandoff

**This stage temporarily replaces the startup program and requires manual recovery from the G4.** It is for a backed-up, expendable 3.9.0 lab SSD only. The repository cannot prepare a disk from scratch. Read the [G4 preflight](s400/00-README.txt), [trial and recovery procedure](s400/01-TRIAL-AND-RESTORE.txt) and [design notes](s400/AUDIT.txt) before using the source. The package instructions assume the folder name `Sahara-Leopard-4.0.0-BootHandoff` on the G4 Desktop.

There is no G3 shell command for 4.0.0. The expected end is a diagnostic HOLD. After the recorded iBook test the G4 verified the restored baseline. See the [hardware log](../CHANGELOG.md#400-boothandoff) for the observed result and limits.

### 4.1.0 through 4.3.0

These checks use the restored Sahara supervisor and the prepared 3.9.0 FireWire test volume. The G4 must have verified the restored baseline after any 4.0.0 startup trial. Keep the backup and recovery files. Leave earlier stages installed.

| Stage | G4 Desktop folder | G3 shell commands in order |
| --- | --- | --- |
| [ConsoleShell](s410/00-README.txt) | `Sahara-Leopard-4.1.0-ConsoleShell` | `source /s410/c.sh` then `s410 c` |
| [ShellReturn](s420/00-README.txt) | `Sahara-Leopard-4.2.0-ShellReturn` | `source /s420/c.sh` then `s420 c` |
| [NativeRelay](s430/00-README.txt) | `Sahara-Leopard-4.3.0-NativeRelay` | `source /s430/c.sh` then `s430 c` |

Work in order. Copy each complete stage folder to the internal G4 Desktop under the name shown. Follow its 00-README.txt and wait for G4 READY before moving the disk. The iBook uses the usual offline Sahara prompt. Follow 01-G3.txt and type `ok` once at the child prompt. Photograph the result and returned parent prompt. Each short run covers 14 checks. The G4 builds the native helper from source. [See the recorded hardware results](../CHANGELOG.md#430-nativerelay).
