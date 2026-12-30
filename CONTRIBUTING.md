# Contributing to Sahara Leopard

## Keeping hardware results and source in sync

Run a hardware checkpoint every ten versions. For routine G3 runs, keep the opening and closing build controls, the new checks and roughly ten recent checks in complete groups. Keep the 46-line photo pauses and allow a full run on demand. Repeat the full suite at each publication milestone and investigate any regression before proceeding.

Publish at x.0.0, x.3.0 and x.6.0, then at the next major version. Confirm each milestone on hardware and prepare the following ten versions before publishing the confirmed checkpoint. Keep ZIP files private and distinguish actual hardware results from offline checks.

Compare both branch tips with the last successful sync. Publish one update per affected branch and skip anything already present. If a sync is interrupted, resume only the missing steps.

Distinguish offline simulation, G4 preparation and G3 hardware results. Preserve other contributors' changes, never force-push and verify each updated branch.

- Use `development` for an experiment. Commit its source, expected result and test notes together. Label simulated results and pending hardware tests explicitly.
- Record an unexpected stop with the version, target address, actual fault PC and wait status. Keep the failed result visible when documenting the fix.
- After confirming the milestone on hardware, bring the reviewed source and results to `main`. Update the README and [hardware log](CHANGELOG.md) together. Check that both branches describe the correct stage.
- Keep Apple binaries, generated test packages, raw logs and personal data out of the public repository. Share a short, redacted summary of each run.

## Checking a change

From the repository root, run all three offline suites with Python 3 and Bash.

```sh
python3 -B -m unittest discover -s diagnostics
python3 -B -m unittest discover -s supervisor
python3 -B -m unittest discover -s bench
```

For a hardware report, include the Mac model, CPU speed, system build, exact diagnostic version and final console lines. For a deliberate stop, compare the **actual** fault PC and exception subcode with the target for that build. A matching wait status alone is insufficient.
