# Contributing to Sahara Leopard

## Keeping hardware results and source in sync

After the 0.41 update, publish at each 0.10 version milestone, starting with 0.50, 0.60 and 0.70. Batch verified changes into one update per affected branch. Run offline tests for every version. Plan routine hardware checks about every 0.10, with the next one around 0.50.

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
