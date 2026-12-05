# AGENTS.md — 17 of 12 Research: series

The control plane for the published works. This repository holds no research: it holds the
report list once, and the checks that keep every copy of it honest.

## Commands

```bash
python -m pytest tests -q                              # 10 tests
python bin/series_audit.py list                        # the works, with revision/gate/CI state
python bin/series_audit.py check --root ~/projects     # drift, from local clones
python bin/series_audit.py check --root ~/projects --online   # plus GitHub API facts
python bin/series_audit.py sync  --root ~/projects     # rewrite every generated block
```

Exit codes: 0 clean, 1 drift, 2 the registry or a repository could not be read.

## The two things that go wrong here

1. **A work is added and a copy of the list is not updated.** `series.json` is the only copy that
   matters; the tables in each paper's `README.md` and the facts block in its `AGENTS.md` are
   generated between markers. `sync` writes them, `check` compares them, and a hand-edit inside a
   marker is a diff the audit rejects.
2. **A workflow is copied from a sibling publication.** It then runs a script that repository does
   not have, CI fails on a missing file, and nothing says why. `templates/gate.yml` is the
   canonical workflow; the audit verifies that every `python <path>.py` a workflow runs exists.

## Boundaries

- Do not edit a generated block by hand. Run `sync`.
- Do not store a fact here that a work already owns. This repository knows the list, the dates and
  the gate state; it does not know what any paper found.
- Do not add a work without a corrections record if its revision is above 1 — the audit refuses it,
  because a revision without one cannot be told from a silent edit.
- `docs/`-scale detail lives in `STEWARDSHIP.md` (the register of shared elements) and
  `templates/` (the files a new work copies).

## If you are dispatching subagents

Read the agent-dispatch skill in the user's skills tree: recon with paths, a destination and a prohibition, a
written artifact at every checkpoint, anti-gaming rules, and a report that cites commands.
