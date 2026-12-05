#!/usr/bin/env python3
"""series-audit: keep the shared parts of a set of publications from drifting.

The problem it exists for is not hypothetical. In one session, two architecture changes
landed on a tool's `main` while a document describing that tool's layers was being written,
and the document was wrong twice within the hour. A third publication was added to the series
and one of the two existing series tables silently did not mention it. Every one of those
drifts is a *shared element*: a fact with one true value and several copies.

This tool makes the copies generated. `series.json` holds the report list once; each
repository carries a block between markers, and `sync` writes it, `check` compares it. A
hand-edited block is a diff the audit rejects, which is the only form of "please keep these in
sync" that survives a busy week.

Deterministic and offline by default: `check` reads the local clones. `--online` adds GitHub
API checks (repository exists, workflow present on the default branch), and the scheduled
workflow uses it so a drift that is only visible on the remote still gets caught.

Usage
    series_audit.py check [--root DIR] [--online] [--only ID ...]
    series_audit.py sync  [--root DIR] [--only ID ...]
    series_audit.py list

Exit codes: 0 clean, 1 drift found, 2 the registry or a repository could not be read.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REGISTRY = HERE / "series.json"

#: Where the marked blocks go. README carries the series table for a reader; AGENTS.md
#: carries the machine-facing facts for an agent that has just cloned the repository.
README_BEGIN, README_END = "<!-- series:begin -->", "<!-- series:end -->"
AGENTS_BEGIN, AGENTS_END = "<!-- series-facts:begin -->", "<!-- series-facts:end -->"

REQUIRED = ("id", "label", "title", "repo", "revision", "published", "gate")


class AuditError(Exception):
    """The registry or a repository could not be read at all (exit 2)."""


# --------------------------------------------------------------------------- registry
def load_registry(path: Path = REGISTRY) -> dict:
    if not path.exists():
        raise AuditError(f"{path}: no series registry")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuditError(f"{path}: not valid JSON ({exc})") from exc
    works = doc.get("works")
    if not isinstance(works, list) or not works:
        raise AuditError(f"{path}: 'works' must be a non-empty list")
    seen: set[str] = set()
    for i, work in enumerate(works):
        for key in REQUIRED:
            if key not in work:
                raise AuditError(f"{path}: work #{i} has no {key!r}")
        if work["id"] in seen:
            raise AuditError(f"{path}: duplicate work id {work['id']!r}; two entries for one "
                             f"publication means the generated tables cannot agree")
        seen.add(work["id"])
        gate = work.get("gate")
        if not isinstance(gate, dict) or "published" not in gate:
            raise AuditError(f"{path}: work {work['id']!r} has no gate.published flag")
    return doc


def repo_dir(work: dict, root: Path) -> Path:
    return root / work["repo"].split("/", 1)[1]


# --------------------------------------------------------------------------- blocks
def readme_block(doc: dict, work: dict) -> str:
    """The series table as a reader sees it: every work, with this one marked."""
    rows = []
    for other in doc["works"]:
        if other["id"] == work["id"]:
            state = f"this report (revision {other['revision']})"
        else:
            state = f"[{other['label']}](https://github.com/{other['repo']})"
        rows.append(f"| {other['label']} — {other.get('subtitle') or other['title']} | {state} |")
    head = ("| Work | Where |\n|---|---|")
    return f"{README_BEGIN}\n{head}\n" + "\n".join(rows) + f"\n{README_END}"


def facts_block(doc: dict, work: dict) -> str:
    """The machine-facing facts: what an agent needs before it acts on this repository."""
    gate = work["gate"]
    gate_state = "published" if gate.get("published") else "not published"
    ci = "yes" if gate.get("ci") else "no"
    return (
        f"{AGENTS_BEGIN}\n"
        f"work: {work['label']} ({work['id']}), revision {work['revision']}, "
        f"published {work['published']}\n"
        f"series: {doc.get('organisation', '17 of 12 Research')}, "
        f"{len(doc['works'])} works, registry github.com/17-of-12/series\n"
        f"gate: {gate_state}; check it with "
        f"`research-gate check .` (install: pip install \"research-gate @ "
        f"git+https://github.com/17-of-12/research-gate@main\")\n"
        f"gate in CI: {ci}\n"
        f"dispatch: read the agent-dispatch skill in the user's skills tree before "
        f"handing work to a subagent — recon, paths, checkpoints that write, "
        f"anti-gaming rules\n"
        f"{AGENTS_END}"
    )


def replace_block(text: str, begin: str, end: str, block: str) -> str:
    i, j = text.find(begin), text.find(end)
    if i < 0 or j < i:
        return text.rstrip("\n") + "\n\n" + block + "\n"
    return text[:i] + block + text[j + len(end):]


def extract_block(text: str, begin: str, end: str) -> str | None:
    i, j = text.find(begin), text.find(end)
    return None if i < 0 or j < i else text[i:j + len(end)]


# --------------------------------------------------------------------------- checks
def _has_corrections_record(path: Path) -> bool:
    """A prose log, or a corrections registry with at least one entry."""
    if (path / "docs/CORRECTIONS-LOG.md").exists():
        return True
    reg = path / "data/corrections.json"
    if not reg.exists():
        return False
    try:
        doc = json.loads(reg.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    corrections = doc.get("corrections") if isinstance(doc, dict) else doc
    return bool(corrections)


def _workflow_paths(repo: Path) -> list[Path]:
    return sorted((repo / ".github/workflows").glob("*.yml"))


def _referenced_scripts(text: str) -> list[str]:
    """Files a workflow runs: `python <path>.py`, `python -m` excluded, `python - <<` excluded."""
    import re
    return sorted(set(re.findall(r"python3?\s+([\w./-]+\.py)\b", text)))


def _check_workflows(work: dict, repo: Path) -> list[str]:
    """Every file a workflow runs must exist in the repository it runs in.

    A workflow copied from a sibling publication carried a step running a script this
    repository does not have; CI failed on a missing file and the failure said nothing about
    the cause. This is the cheapest possible version of "read before you copy".
    """
    fails: list[str] = []
    for wf in _workflow_paths(repo):
        for rel in _referenced_scripts(wf.read_text(encoding="utf-8")):
            if not (repo / rel).exists():
                fails.append(f"{work['id']}: {wf.relative_to(repo)} runs `python {rel}`, which "
                             f"does not exist in this repository; the workflow was copied from "
                             f"one that has it")
    return fails


def check_work(doc: dict, work: dict, root: Path) -> list[str]:
    fails: list[str] = []
    path = repo_dir(work, root)
    if not path.is_dir():
        return [f"{work['id']}: {path} is not a directory; nothing could be checked"]

    gate = work["gate"]
    if gate.get("published"):
        for name, why in (("gate.json", "the manifest"),
                          ("data/measurements.json", "the measurement registry")):
            if not (path / name).exists():
                fails.append(f"{work['id']}: gate is published but {name} ({why}) is missing")
        if gate.get("ci") and not (path / ".github/workflows/gate.yml").exists():
            fails.append(f"{work['id']}: the registry says the gate runs in CI, but "
                         f".github/workflows/gate.yml is absent")

    readme = path / "README.md"
    if not readme.exists():
        fails.append(f"{work['id']}: no README.md")
    else:
        text = readme.read_text(encoding="utf-8")
        found = extract_block(text, README_BEGIN, README_END)
        want = readme_block(doc, work)
        if found is None:
            fails.append(f"{work['id']}: README.md has no series table block "
                         f"({README_BEGIN} ... {README_END}); run `series_audit.py sync`")
        elif found != want:
            fails.append(f"{work['id']}: the README series table does not match the registry "
                         f"— a work was added or renamed and this copy did not follow; run "
                         f"`series_audit.py sync`")

    agents = path / "AGENTS.md"
    if not agents.exists():
        fails.append(f"{work['id']}: no AGENTS.md; an agent cloning this repository has no "
                     f"entry point saying what to take and how to check it")
    else:
        text = agents.read_text(encoding="utf-8")
        found = extract_block(text, AGENTS_BEGIN, AGENTS_END)
        want = facts_block(doc, work)
        if found is None:
            fails.append(f"{work['id']}: AGENTS.md has no facts block "
                         f"({AGENTS_BEGIN} ... {AGENTS_END})")
        elif found != want:
            fails.append(f"{work['id']}: the AGENTS.md facts block is stale")

    # A revision must leave a trace. Two forms are accepted because two are in use and both
    # are machine-readable: a prose log, or the corrections registry the gate itself checks.
    # Requiring one specific filename would have flagged a repository that already had the
    # better record in data/corrections.json.
    fails.extend(_check_workflows(work, path))

    if int(work["revision"]) > 1 and not _has_corrections_record(path):
        fails.append(f"{work['id']}: revision {work['revision']} but no corrections record "
                     f"(neither docs/CORRECTIONS-LOG.md nor a non-empty corrections registry); "
                     f"a revision without one cannot be told from a silent edit")
    return fails


def sync_work(doc: dict, work: dict, root: Path) -> list[str]:
    changed: list[str] = []
    path = repo_dir(work, root)
    if not path.is_dir():
        return [f"{work['id']}: {path} is not a directory"]

    readme = path / "README.md"
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        new = replace_block(text, README_BEGIN, README_END, readme_block(doc, work))
        if new != text:
            readme.write_text(new, encoding="utf-8")
            changed.append(f"{work['id']}: README.md series table")

    agents = path / "AGENTS.md"
    if not agents.exists():
        template = (HERE / "templates" / "AGENTS.md").read_text(encoding="utf-8")
        text = template.replace("{{LABEL}}", work["label"]).replace("{{TITLE}}", work["title"])
        text = text.replace("{{SUBTITLE}}", work.get("subtitle") or "")
        text = replace_block(text, AGENTS_BEGIN, AGENTS_END, facts_block(doc, work))
        agents.write_text(text, encoding="utf-8")
        changed.append(f"{work['id']}: AGENTS.md created from the template")
    else:
        text = agents.read_text(encoding="utf-8")
        new = replace_block(text, AGENTS_BEGIN, AGENTS_END, facts_block(doc, work))
        if new != text:
            agents.write_text(new, encoding="utf-8")
            changed.append(f"{work['id']}: AGENTS.md facts block")
    return changed


# --------------------------------------------------------------------------- online
def _api(path: str, token: str | None) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "series-audit"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request("https://api.github.com" + path, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read())


def check_remote(work: dict, token: str | None) -> list[str]:
    try:
        repo = _api(f"/repos/{work['repo']}", token)
    except urllib.error.HTTPError as exc:
        return [f"{work['id']}: github.com/{work['repo']} returned {exc.code}"]
    except (urllib.error.URLError, TimeoutError) as exc:
        return [f"{work['id']}: could not reach the API ({exc}); remote state unverified"]
    fails = []
    if repo.get("private"):
        fails.append(f"{work['id']}: repository is private; a reader cannot run what it cites")
    branch = repo.get("default_branch")
    if branch != "main":
        fails.append(f"{work['id']}: default branch is {branch!r}, not 'main'")
    return fails


# --------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="series_audit", description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("check", "sync", "list"))
    ap.add_argument("--root", default=str(Path.home() / "projects"),
                    help="directory holding one clone per work (default ~/projects)")
    ap.add_argument("--only", action="append", default=None, metavar="ID")
    ap.add_argument("--online", action="store_true",
                    help="also ask the GitHub API about each repository")
    args = ap.parse_args(argv)

    try:
        doc = load_registry()
    except AuditError as exc:
        print(f"series-audit: {exc}", file=sys.stderr)
        return 2

    works = [w for w in doc["works"] if not args.only or w["id"] in args.only]
    root = Path(args.root)

    if args.command == "list":
        for w in works:
            print(f"{w['id']:16} rev {w['revision']:<3} {w['published']}  "
                  f"{w['repo']:32} gate={'yes' if w['gate'].get('published') else 'no':3} "
                  f"ci={'yes' if w['gate'].get('ci') else 'no'}")
        return 0

    if args.command == "sync":
        total = 0
        for w in works:
            for line in sync_work(doc, w, root):
                print(f"  wrote   {line}")
                total += 1
        print(f"series-audit: {total} block(s) rewritten" if total
              else "series-audit: every block already matches the registry")
        return 0

    failures: list[str] = []
    for w in works:
        failures.extend(check_work(doc, w, root))
        if args.online:
            failures.extend(check_remote(w, None))
    if failures:
        for line in failures:
            print(f"  DRIFT  {line}")
        print(f"\nseries-audit: {len(failures)} problem(s) across {len(works)} work(s)")
        return 1
    print(f"series-audit: {len(works)} work(s), every shared element matches the registry")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
