# Contributing to Sahara Leopard

## Keeping hardware results and source in sync

Test changes offline and use cumulative hardware checkpoints every 0.10. Publish 2.30 after its confirmed iBook pass. From then on, publish every 0.30 once the following 0.10 package has been built. For example, publish through 2.60 when 2.70 is built, then through 2.90 when 3.00 is built. Keep ZIP files private and distinguish actual hardware results from offline checks.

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
