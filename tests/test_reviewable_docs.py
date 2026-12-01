"""Review front matter parsing and badges (the one 'what does reviewed mean')."""
from pathlib import Path

from seacar_seagrass_to_dwc.reviewable_docs import read_reviewable_doc, review_badge

DOC = """\
---
instructions: |-
  What to write.
generated_by: "claude-sonnet-4, 2026-12-01"
reviewed: true
reviewed_by: "a human"
reviewed_at: "2026-12-02"
---
Body text here.
"""


def test_read_reviewable_doc(tmp_path: Path):
    path = tmp_path / "transformation.md"
    path.write_text(DOC)
    fm, body = read_reviewable_doc(path)
    assert fm["reviewed"] is True
    assert fm["generated_by"].startswith("claude-sonnet-4")
    assert body == "Body text here."


def test_read_missing_file(tmp_path: Path):
    fm, body = read_reviewable_doc(tmp_path / "nope.md")
    assert fm == {} and body == ""


def test_badge_states():
    drafted = {"generated_by": "model, 2026-12-01", "reviewed": False}
    reviewed = {"generated_by": "model", "reviewed": True, "reviewed_by": "j", "reviewed_at": "2026-12-02"}
    assert "Not yet reviewed" in review_badge(drafted)
    assert "✅" in review_badge(reviewed)
    assert "Not yet drafted" in review_badge({})
