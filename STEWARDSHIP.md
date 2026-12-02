# Stewardship

How the shared parts of a growing set of publications stay consistent, and what a session may
change without asking.

## Why this repository exists

One session produced four concrete drifts: two architecture changes landed on a tool's `main`
while documents describing that tool were being written, and a third publication joined the
series without appearing in one of the two existing series tables. None was caught by a person
remembering; one was caught by a byte comparison in a converter.

The rule that follows: **any fact with one true value gets one copy, and every other appearance
is generated from it or checked against it.** `series.json` is that copy for the report list.

## The register of shared elements

| element | canonical copy | how it propagates |
|---|---|---|
| the report list, titles, revisions, publication dates | `series.json` here | `series_audit.py sync` writes the marked blocks in each repository |
| the series table in a paper's README | generated | between `<!-- series:begin -->` markers |
| the machine-facing facts an agent needs on entry | generated | `AGENTS.md`, between `<!-- series-facts:begin -->` markers |
| the gate's layer list | `research_gate/layers/__init__.py` (`ORDER`) | tests assert the docs enumerate it exactly |
| badge values (version, licence, python) | `scripts/make_badges.py` + `pyproject.toml` | generated, filename carries the version |
| licence and citation blocks | each repository's `LICENSE`, `CITATION.cff` | checked by this audit for presence, not content |

## What a session may change without asking

The test is whether the change alters **what a publication asserts** or only **whether it can be
checked**:

- *Checkability* — publishing registries, wiring CI, adding `AGENTS.md`, regenerating a series
  table, fixing a broken link, correcting documentation to match shipped code. Do it, commit it,
  report it.
- *Content* — changing a number, a table cell, a stated count, a claim, a conclusion. Requires a
  corrections entry with the reason, appended rather than rewritten, in the same commit.

This distinction cost a session two rounds of needless hesitation before it was written down. It
is recorded here so it is not re-derived: a published artifact is a record, and what makes a
record trustworthy is that changes leave a trace — not that someone granted permission.

## Adding a work

1. Add it to `series.json` (id, label, title, subtitle, repo, revision, published, gate).
2. `series_audit.py sync` — writes the tables and `AGENTS.md` blocks in every repository.
3. Commit each repository with a message naming the new work.
4. If the work has no gate yet, `gate.published` stays false; the audit reports it as ungated
   rather than pretending it is checked.

## Dispatching work against these repositories

Two dispatches in one session against the same codebase produced opposite results, and the
difference was the brief. The playbook is `/home/user/skills/agent-dispatch.md`; the short
version, because it is the part that keeps being re-learned:

- Recon the tree first and put the **paths** in the brief. An agent with a different training
  base will not assume your layout.
- Name the destination *and* the prohibition, absolutely, and say which files are the pattern
  to follow.
- Break the work into ordered checkpoints that each write to disk. A run with two thousand reads
  and one write is a failed run.
- State the anti-gaming rule: a waiver that exists to silence a failure is not a waiver, and a
  failure left standing with an explanation is the better outcome.
- Require a verbose report that names commands, not conclusions, and re-run the claim rather
  than trusting it.

Context is not the constraint — compaction handles it. Checking last instead of first is the
constraint, and it is what produced both of the retractions recorded in this project.

## Adding a shared element

Add it to the register above with its canonical copy and how it propagates. If it cannot be
generated or checked, say so explicitly — an element that depends on memory is the failure this
document exists to prevent.

## Known limits

- The audit checks *presence and agreement*, not meaning: a series table can be correctly
  generated from a wrong `series.json`, and `AGENTS.md` can faithfully describe a repository
  whose gate is failing.
- `--online` verifies that a repository exists and is public; it does not read the remote tree,
  so a local clone that is behind `origin` passes until someone fetches.
- Science is not checked here. The register keeps the scaffolding honest; whether a metric means
  what its name says is a separate question, and a harder one.
