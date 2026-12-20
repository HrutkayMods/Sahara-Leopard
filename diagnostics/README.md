# Diagnostic source

The lab uses a G4 booted from its own disk to prepare copies on a separate FireWire test volume. The iBook then boots that volume with its root mounted read-only. The scripts here cover selected stages of that workflow. They cannot create the initial boot environment.

## G3 test folders

Use a lowercase `s` followed by the stage number for test folders from 0.29 onward. Starting with 0.30, name the G3 shell script `c.sh` in the package, installer, verification checks and test instructions.

From 0.30 onward, use `acc` in the argument check, shell prompt and usage instructions. Keep the explicit confirmation and read-only mount checks. For 0.32, enter these commands separately.

```sh
source /s32/c.sh
s32 acc
```

Leave existing installations unchanged. For 0.31 use `source /s31/c.sh` followed by `s31 acc`. For 0.29 use `source /s29/checks.sh` followed by `s29 accepted`. For 0.28 use `source /Sahara28/checks.sh`.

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

For the intentional stops through 0.31, a pass requires the right build, the expected fault PC and exception subcode, raw wait status 4 and a completed supervisor run. An early stop or a different address is useful evidence. Record it before rebooting. The interactive supervisor has no overall timeout. [0.32](#032-crossprocess) instead requires a clean exit and an explicit pass line.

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
