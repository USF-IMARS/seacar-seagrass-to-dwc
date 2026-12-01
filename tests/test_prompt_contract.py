"""Prompt/contract drift test: the prompt and docs must name every contract
column, or the AI stage will write tables the validator rejects."""
from pathlib import Path

from seacar_seagrass_to_dwc import contract

REPO = Path(__file__).resolve().parents[1]


def test_prompt_names_every_contract_column():
    text = (REPO / "prompts" / "transformation.md").read_text()
    # the prompt points at docs/dwc-target.md as the authoritative column list;
    # it must at least mention each table's contract columns by name
    for column in contract.EVENT_COLUMNS + contract.OCCURRENCE_COLUMNS + contract.EMOF_COLUMNS:
        assert column in text, f"prompts/transformation.md never mentions {column!r}"


def test_docs_name_every_contract_column():
    text = (REPO / "docs" / "dwc-target.md").read_text()
    for column in contract.EVENT_COLUMNS + contract.OCCURRENCE_COLUMNS + contract.EMOF_COLUMNS:
        assert column in text, f"docs/dwc-target.md never mentions {column!r}"


def test_prompt_placeholders_match_renderer():
    from seacar_seagrass_to_dwc.ai import render_prompt
    text = render_prompt("570", REPO)
    for placeholder in ["{{DATASET_ID}}", "{{REPO_ROOT}}", "{{DATE}}", "{{RAW_DIR}}",
                        "{{PROFILE_DIR}}", "{{DATASETS_DIR}}", "{{TRANSFORMATIONS_DIR}}"]:
        assert placeholder not in text, f"{placeholder} left unrendered"
    assert "570" in text and str(REPO) in text
