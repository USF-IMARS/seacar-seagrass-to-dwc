"""make run skips datasets that already have an archive unless asked to rebuild."""
import pytest

from seacar_seagrass_to_dwc import pipeline


@pytest.fixture
def calls(monkeypatch):
    seen = []
    monkeypatch.setattr(pipeline, "run_fetch", lambda d: seen.append(("fetch", d)))
    monkeypatch.setattr(pipeline, "run_transform", lambda d, force=False: seen.append(("transform", d, force)))
    monkeypatch.setattr(pipeline, "run_archive", lambda d: seen.append(("archive", d)))
    monkeypatch.setattr(pipeline, "stage", lambda d: "archived" if d == "1" else None)
    return seen


def test_archived_datasets_are_skipped(calls):
    assert pipeline.run_batch(["1", "2"]) == 0
    assert [c[1] for c in calls] == ["2", "2", "2"]


@pytest.mark.parametrize("flags, force", [({"rebuild": True}, False), ({"force": True}, True)])
def test_rebuild_and_force_rerun_archived(calls, flags, force):
    pipeline.run_batch(["1"], **flags)
    assert calls == [("fetch", "1"), ("transform", "1", force), ("archive", "1")]
