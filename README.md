# 17 of 12 Research — series

The control plane for the published works: the report list in one place, and the checks that
keep the copies of it honest.

This repository holds no research. It holds `series.json` — the canonical list of publications,
their revisions and dates — plus `bin/series_audit.py`, which generates the series table and the
`AGENTS.md` facts block in every publication repository and fails CI when either has drifted.

## Why it exists

One session produced four drifts in an hour: two architecture changes landed on a tool's `main`
while documents describing that tool were being written, and a third publication joined the
series without appearing in one of the existing series tables. None was caught by a person
remembering. One was caught by a byte comparison.

The rule: **a fact with one true value gets one copy, and every other appearance is generated or
checked.** See [STEWARDSHIP.md](STEWARDSHIP.md) for the register of shared elements and for what
a session may change without asking.

## Use

```bash
python bin/series_audit.py list                 # the works, with revision, gate and CI state
python bin/series_audit.py check --root ~/projects        # drift, from local clones
python bin/series_audit.py check --root ~/projects --online   # plus GitHub API facts
python bin/series_audit.py sync  --root ~/projects        # rewrite every generated block
```

Exit codes: 0 clean, 1 drift, 2 the registry or a repository could not be read.

## Adding a work

Add it to `series.json`, run `sync`, commit each repository. If the work has no gate yet, set
`gate.published` false — the audit reports it as ungated rather than implying it is checked.

## Licence

MITNC-1.0 (`LicenseRef-MITNC-1.0`) — see [`LICENSE`](LICENSE). The works themselves are
licensed per repository.
