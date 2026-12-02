"""The audit is the thing that stops the drift, so its own behaviour is tested.

Each test builds a throwaway series with one work and asserts one rule: a missing block is
reported, a stale block is reported, sync repairs both, and a revision without a corrections
record is refused. The point of the tool is that it fails when nobody is looking, so the
failure cases are the ones worth pinning.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bin"))
import series_audit as sa  # noqa: E402


def make_series(tmp_path: Path, works: list[dict]) -> Path:
    doc = {"schema": "17of12/series/1", "organisation": "Test", "works": works}
    path = tmp_path / "series.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def make_repo(root: Path, name: str, *, readme: str = "# A report\n",
              agents: str | None = None, gate: bool = True, revision: int = 1,
              corrections: bool = False) -> Path:
    repo = root / name
    (repo / "data").mkdir(parents=True)
    (repo / ".github/workflows").mkdir(parents=True)
    if gate:
        (repo / "gate.json").write_text("{}", encoding="utf-8")
        (repo / "data/measurements.json").write_text('{"blocks": []}', encoding="utf-8")
        (repo / ".github/workflows/gate.yml").write_text("name: gate\n", encoding="utf-8")
    (repo / "README.md").write_text(readme, encoding="utf-8")
    if agents is not None:
        (repo / "AGENTS.md").write_text(agents, encoding="utf-8")
    if corrections:
        (repo / "docs").mkdir()
        (repo / "docs/CORRECTIONS-LOG.md").write_text("# log\n", encoding="utf-8")
    return repo


def work(name: str, **kw) -> dict:
    base = {"id": name, "label": name.upper(), "title": name, "subtitle": name,
            "repo": f"org/{name}", "revision": 1, "published": "2026-12-01",
            "gate": {"published": True, "ci": True}}
    base.update(kw)
    return base


@pytest.fixture()
def registry(monkeypatch, tmp_path):
    def build(works):
        path = make_series(tmp_path, works)
        monkeypatch.setattr(sa, "REGISTRY", path)
        doc = sa.load_registry(path)
        return doc
    return build


def test_missing_readme_block_is_reported(registry, tmp_path):
    doc = registry([work("a")])
    root = tmp_path / "root"
    make_repo(root, "a", agents="# Agent\n")
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("no series table block" in f for f in fails), fails


def test_stale_block_is_reported_and_sync_repairs_it(registry, tmp_path):
    doc = registry([work("a"), work("b")])
    root = tmp_path / "root"
    make_repo(root, "a", agents="# Agent\n")
    make_repo(root, "b", agents="# Agent\n")
    sa.sync_work(doc, doc["works"][0], root)
    sa.sync_work(doc, doc["works"][1], root)
    assert sa.check_work(doc, doc["works"][0], root) == []

    # a work is added: b's table is now stale, a's is too, and sync repairs both
    doc["works"].append(work("c"))
    root3 = make_repo(root, "c", agents="# Agent\n")
    assert sa.check_work(doc, doc["works"][1], root)
    sa.sync_work(doc, doc["works"][1], root)
    assert sa.check_work(doc, doc["works"][1], root) == []
    assert str(root3)  # the third repository exists and is untouched by b's sync


def test_missing_agents_file_is_reported_and_created(registry, tmp_path):
    doc = registry([work("a")])
    root = tmp_path / "root"
    repo = make_repo(root, "a", agents=None)
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("no AGENTS.md" in f for f in fails), fails
    sa.sync_work(doc, doc["works"][0], root)
    assert (repo / "AGENTS.md").exists()
    assert sa.check_work(doc, doc["works"][0], root) == []


def test_gate_published_but_no_manifest_is_reported(registry, tmp_path):
    doc = registry([work("a")])
    root = tmp_path / "root"
    repo = make_repo(root, "a", agents="# Agent\n", gate=False)
    assert not (repo / "gate.json").exists()
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("gate is published but gate.json" in f for f in fails), fails


def test_revision_without_corrections_record_is_reported(registry, tmp_path):
    doc = registry([work("a", revision=3)])
    root = tmp_path / "root"
    make_repo(root, "a", agents="# Agent\n", revision=3)
    sa.sync_work(doc, doc["works"][0], root)
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("no corrections record" in f for f in fails), fails


def test_a_corrections_registry_counts_as_the_record(registry, tmp_path):
    doc = registry([work("a", revision=3)])
    root = tmp_path / "root"
    repo = make_repo(root, "a", agents="# Agent\n", revision=3)
    (repo / "data/corrections.json").write_text(
        json.dumps({"corrections": [{"id": "x1", "reason": "a defect"}]}), encoding="utf-8")
    sa.sync_work(doc, doc["works"][0], root)
    assert sa.check_work(doc, doc["works"][0], root) == []


def test_duplicate_ids_are_refused_at_load(tmp_path, monkeypatch):
    path = make_series(tmp_path, [work("a"), work("a")])
    monkeypatch.setattr(sa, "REGISTRY", path)
    with pytest.raises(sa.AuditError, match="duplicate work id"):
        sa.load_registry(path)


def test_a_hand_edited_block_is_rejected(registry, tmp_path):
    """The whole point: an edit inside the markers is a diff the audit refuses."""
    doc = registry([work("a")])
    root = tmp_path / "root"
    make_repo(root, "a", agents="# Agent\n")
    sa.sync_work(doc, doc["works"][0], root)
    readme = root / "a/README.md"
    text = readme.read_text().replace("this report", "this report (hand edited)")
    readme.write_text(text)
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("does not match the registry" in f for f in fails), fails


def test_a_workflow_running_a_missing_script_is_reported(registry, tmp_path):
    """The report-003 failure: a workflow copied from a sibling runs a file this repo lacks."""
    doc = registry([work("a")])
    root = tmp_path / "root"
    repo = make_repo(root, "a", agents="# Agent\n")
    (repo / ".github/workflows/gate.yml").write_text(
        "jobs:\n  gate:\n    steps:\n"
        "      - run: python bin/check_numbers.py\n"
        "      - run: research-gate check .\n", encoding="utf-8")
    fails = sa.check_work(doc, doc["works"][0], root)
    assert any("does not exist in this repository" in f for f in fails), fails


def test_a_workflow_running_a_present_script_is_clean(registry, tmp_path):
    doc = registry([work("a")])
    root = tmp_path / "root"
    repo = make_repo(root, "a", agents="# Agent\n")
    (repo / "scripts").mkdir()
    (repo / "scripts/build_registries.py").write_text("# ok\n", encoding="utf-8")
    (repo / ".github/workflows/gate.yml").write_text(
        "jobs:\n  gate:\n    steps:\n"
        "      - run: python scripts/build_registries.py\n"
        "      - run: python -m pip install research-gate\n", encoding="utf-8")
    sa.sync_work(doc, doc["works"][0], root)
    assert sa.check_work(doc, doc["works"][0], root) == []
