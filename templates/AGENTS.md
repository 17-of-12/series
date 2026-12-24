# AGENTS.md — {{LABEL}}: {{TITLE}}

{{SUBTITLE}}

You are in a 17 of 12 Research publication repository. Read this file before acting; it exists
so that an agent can use the work without a research phase and without inheriting a defect.

<!-- series-facts:begin -->
<!-- series-facts:end -->

## What is here

| path | what it is | take it? |
|---|---|---|
| `paper/` | the typeset report and its LaTeX source | yes — cite it |
| `data/` | the registries that make the report machine-checkable | yes — they are the evidence |
| `docs/CORRECTIONS-LOG.md` | every retraction and correction, with reasons | yes — read before quoting a number |
| `gate.json` | the manifest naming this publication's registries | yes — it is the entry point |
| `README.md` | for a human: what was found and what was not | start here |

## How to check it yourself

```bash
python -m pip install "research-gate @ git+https://github.com/17-of-12/research-gate@main"
research-gate check .        # 0 clean, 1 blocking defect, 2 manifest error
research-gate coverage .     # the items a reader still has to judge
```

`check` recomputes every registered number from a hashed receipt, matches every table cell and
prose number to a measurement, and verifies the release manifest. It does not establish that the
experiment happened, that the interpretation is right, or that the result reproduces — see
`docs/LIMITS.md` in research-gate for what a green run does and does not mean.

## What to be careful with

- **The findings are part of the artefact.** If `GATE-FINDINGS.md` or the corrections log names
  an open defect, do not quote the affected number without reading it. A method can be sound
  while a figure in it is not.
- **Numbers are registered, not typed.** If you need a number, take it from `data/` or the
  paper, and cite the measurement id; do not retype it into your own document without pinning
  where it came from.
- **The publication is a record, not a draft.** Corrections are appended with a reason; nothing
  is silently rewritten.

## If you are dispatching agents against this repository

Read the agent-dispatch skill in the user's skills tree first. The short version: recon the tree and put the
paths in the brief; name the destination and the prohibition; require a written artifact at every
checkpoint; state that a waiver which silences a failure is not a waiver; and ask for a verbose
report that cites commands rather than conclusions.

## Licence and citation

Code is MITNC-1.0, prose and data are CC BY 4.0 unless the repository says otherwise; see `LICENSE`
and `NOTICE.md`. Cite with `CITATION.cff`. The work is independent research: not
university-sponsored, not peer reviewed.
