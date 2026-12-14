"""docs_scaffold: create-if-missing semantics and sign-off preservation."""
from pathlib import Path

from seacar_seagrass_to_dwc import docs_scaffold
from seacar_seagrass_to_dwc.reviewable_docs import read_reviewable_doc


def test_ensure_summary_creates_and_never_overwrites(tmp_path: Path):
    d1 = docs_scaffold.ensure_summary("570", tmp_path / "datasets")
    text = (d1 / "summary.md").read_text()
    assert 'program_id: "570"' in text
    assert "reviewed: false" in text

    (d1 / "summary.md").write_text("---\nprogram_id: \"570\"\n---\nhuman edits")
    d2 = docs_scaffold.ensure_summary("570", tmp_path / "datasets")
    assert read_reviewable_doc(d2 / "summary.md")[1] == "human edits"
    assert d1 == d2


def test_fill_archive_summary_preserves_review_state(tmp_path: Path):
    archive_root = tmp_path / "archives" / "570"
    path = archive_root / "archive_summary.md"

    docs_scaffold.fill_archive_summary(archive_root, "570", "2026-12-01", ["# body", "counts"])
    fm, body = read_reviewable_doc(path)
    assert fm["reviewed"] is False and "counts" in body

    # human signs off, then a rebuild happens -- sign-off survives
    fm, _ = read_reviewable_doc(path)
    text = path.read_text().replace("reviewed: false", "reviewed: true")
    text = text.replace("reviewed_by: null", 'reviewed_by: "jane"')
    text = text.replace("reviewed_at: null", "reviewed_at: 2026-12-02")  # unquoted: a YAML date
    path.write_text(text)

    docs_scaffold.fill_archive_summary(archive_root, "570", "2026-12-03", ["# rebuilt"])
    fm, body = read_reviewable_doc(path)
    assert fm["reviewed"] is True
    assert fm["reviewed_by"] == "jane"
    assert str(fm["reviewed_at"]) == "2026-12-02"
    assert "rebuilt" in body
