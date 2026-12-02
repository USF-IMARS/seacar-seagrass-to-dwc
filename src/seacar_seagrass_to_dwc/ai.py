"""Run the transformation prompt through the opencode CLI and enforce the
output contract.

Flow per dataset (one titled opencode session, so the model keeps its context):

1. render prompts/transformation.md's placeholders for this dataset
2. `opencode run --auto [--model M] --title <title> "<prompt>"`
3. check the output contract: every expected file exists, the three tables
   parse with exactly the contract columns, keys are unique, joins are valid,
   and profile.json carries its required keys
4. on missing outputs or contract failures, continue the same session with the
   failure text as a nudge, up to MAX_ATTEMPTS, rotating through opencode's
   free models when a run fails outright

Everything here is the automation wrapper -- the judgment lives in the prompt
(prompts/transformation.md) and the contract (contract.py / docs/dwc-target.md).
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import subprocess
from pathlib import Path

from . import contract

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3  # nudge rounds within one model before rotating
PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "transformation.md"

REQUIRED_PROFILE_KEYS = ["record_counts", "exclusions", "warnings"]
EXPECTED_OUTPUTS = [
    "transformation.md",
    "transform.py",
    "output/event.csv",
    "output/occurrence.csv",
    "output/emof.csv",
    "output/dataset.json",
    "output/profile.json",
]

# Default rotation order for the AI stage. Keep this list limited to free
# opencode models: `opencode models | grep '^opencode/.*-free$'`.
FREE_MODELS = [
    "opencode/seaglass-alpha-free",
    "opencode/tidepool-alpha-free",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/hy4-flash-free",
    "opencode/iceman-free",
    "opencode/flint-40b-free",
    "opencode/nemotron-3.5-lightning-free",
]


class AIStageError(Exception):
    """The AI transform stage failed after all attempts."""


def render_prompt(dataset_id: str, repo_root: Path) -> str:
    today = datetime.date.today().isoformat()
    return (
        PROMPT_PATH.read_text(encoding="utf-8")
        .replace("{{DATASET_ID}}", dataset_id)
        .replace("{{REPO_ROOT}}", str(repo_root))
        .replace("{{DATE}}", today)
        .replace("{{RAW_DIR}}", "data/raw")
        .replace("{{PROFILE_DIR}}", "data/profile")
        .replace("{{DATASETS_DIR}}", "datasets")
        .replace("{{TRANSFORMATIONS_DIR}}", "transformations")
        .replace("{{ARCHIVES_DIR}}", "archives")
    )


def _is_free_model(model: str) -> bool:
    return model.startswith("opencode/") and model.endswith("-free")


def _models() -> list[str]:
    """Return only opencode free models.

    OPENCODE_MODEL / OPENCODE_FALLBACK_MODELS may reorder or narrow the
    rotation, but every requested id must be an ``opencode/*-free`` model.
    With no override the full FREE_MODELS rotation is used.
    """
    requested: list[str] = []
    if os.environ.get("OPENCODE_MODEL"):
        requested.append(os.environ["OPENCODE_MODEL"])
    fallbacks = os.environ.get("OPENCODE_FALLBACK_MODELS", "")
    requested += [m for m in fallbacks.replace(",", " ").split() if m]

    invalid = sorted({m for m in requested if not _is_free_model(m)})
    if invalid:
        raise AIStageError(
            "the AI stage only uses opencode free models (opencode/*-free); "
            f"rejected: {', '.join(invalid)}"
        )

    # Preserve caller order while removing duplicates.
    return list(dict.fromkeys(requested)) or list(FREE_MODELS)


def _opencode_args(model: str | None, title: str | None = None, session_id: str | None = None) -> list[str]:
    args = ["run", "--auto"]
    if model:
        args += ["--model", model]
    if title:
        args += ["--title", title]
    if session_id:
        args += ["--session", session_id]
    return args


def _run_opencode(prompt: str, model: str | None, title: str) -> int:
    """Run opencode in a fresh subprocess (so it doesn't recurse into this
    session). Returns the exit code."""
    bin_ = os.environ.get("OPENCODE_BIN", "opencode")
    args = [bin_] + _opencode_args(model, title=title) + [prompt]
    logger.info("opencode: %s", " ".join(args[:6]))
    return subprocess.run(args, cwd=str(Path.cwd())).returncode


def _continue_session(prompt: str, model: str | None, session_id: str | None) -> int:
    bin_ = os.environ.get("OPENCODE_BIN", "opencode")
    if session_id:
        args = [bin_] + _opencode_args(model, session_id=session_id) + [prompt]
    else:
        args = [bin_] + _opencode_args(model) + ["--continue", prompt]
    return subprocess.run(args, cwd=str(Path.cwd())).returncode


def validate_outputs(dataset_id: str, transformation_dir: Path) -> tuple[list[str], list[str]]:
    """Enforce the output contract on a transformation's outputs.

    Returns (errors, warnings). Missing files, wrong columns, bad keys,
    broken joins, and absent profile.json keys are all errors here -- this is
    the loop that keeps the AI stage honest before any human sees it.
    """
    errors: list[str] = []
    warnings: list[str] = []

    missing = [rel for rel in EXPECTED_OUTPUTS if not (transformation_dir / rel).is_file()]
    if missing:
        errors.append(f"missing output file(s): {', '.join(missing)}")
        return errors, warnings

    try:
        event = contract.read_table(transformation_dir / "output" / "event.csv", contract.EVENT_COLUMNS)
        occurrence = contract.read_table(transformation_dir / "output" / "occurrence.csv", contract.OCCURRENCE_COLUMNS)
        emof = contract.read_table(transformation_dir / "output" / "emof.csv", contract.EMOF_COLUMNS)
    except (ValueError, FileNotFoundError) as exc:
        errors.append(str(exc))
        return errors, warnings

    table_errors, table_warnings = contract.validate_tables(event, occurrence, emof)
    errors.extend(table_errors)
    warnings.extend(table_warnings)

    try:
        profile = json.loads((transformation_dir / "output" / "profile.json").read_text(encoding="utf-8"))
        if not isinstance(profile, dict):
            errors.append("profile.json: expected a JSON object")
        else:
            for key in REQUIRED_PROFILE_KEYS:
                if key not in profile:
                    errors.append(f"profile.json: missing required key {key!r}")
    except json.JSONDecodeError as exc:
        errors.append(f"profile.json: invalid JSON: {exc}")

    return errors, warnings


def run_transform(
    dataset_id: str,
    repo_root: Path,
    transformation_dir: Path | None = None,
    force: bool = False,
) -> dict:
    """Generate (or regenerate) a dataset's transformation via opencode.

    Returns a result dict {ok, attempts, model_used, errors, warnings}.
    Raises AIStageError after all attempts fail, after recording error.log.
    """
    if not PROMPT_PATH.is_file():
        raise AIStageError(f"prompt template not found: {PROMPT_PATH}")

    transformation_dir = transformation_dir or repo_root / "transformations" / dataset_id
    transformation_dir.mkdir(parents=True, exist_ok=True)

    if not force:
        errors, _ = validate_outputs(dataset_id, transformation_dir)
        if not errors:
            return {"ok": True, "attempts": 0, "model_used": None, "errors": [], "skipped": True}

    if not (repo_root / "data" / "raw" / dataset_id).is_dir():
        raise AIStageError(
            f"no fetched data for dataset {dataset_id} under data/raw/{dataset_id} "
            "(run the fetch stage first)"
        )

    prompt = render_prompt(dataset_id, repo_root)
    title = f"seacar-seagrass transform {dataset_id}"
    models = _models()

    errors: list[str] = []
    warnings: list[str] = []
    for model_index, model in enumerate(models):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            logger.info(
                "dataset %s: opencode transform attempt %d (model %s, round %d/%d)",
                dataset_id, attempt, model, model_index + 1, len(models),
            )
            code = _run_opencode(prompt, model, title)
            errors, warnings = validate_outputs(dataset_id, transformation_dir)
            if not errors and code == 0:
                return {"ok": True, "attempts": attempt, "model_used": model, "errors": [], "warnings": warnings}
            if code != 0 and not errors:
                errors = [f"opencode exited with code {code} and produced no valid outputs"]

            nudge = (
                "Your previous run did not satisfy the output contract. Fix and complete it now, "
                "in the same task: write the missing/incorrect files, rerun transform.py, and "
                "re-check every contract requirement before replying. Failures reported:\n- "
                + "\n- ".join(errors[:15])
                + f"\n(This is fix attempt {attempt} of {MAX_ATTEMPTS}.)"
            )
            if attempt < MAX_ATTEMPTS:
                code = _continue_session(nudge, model, session_id=None)
                errors, warnings = validate_outputs(dataset_id, transformation_dir)
                if not errors:
                    return {
                        "ok": True,
                        "attempts": attempt,
                        "model_used": model,
                        "errors": [],
                        "warnings": warnings,
                    }
        logger.warning("dataset %s: model %s exhausted; %s", dataset_id, model,
                       "rotating to next model" if model_index + 1 < len(models) else "no models left")

    error_log = transformation_dir / "error.log"
    error_log.write_text(
        f"# AI transform failed {datetime.date.today().isoformat()}\n"
        + "\n".join(f"- {e}" for e in errors)
        + "\n"
    )
    raise AIStageError(
        f"dataset {dataset_id}: AI transform failed after {len(models) * MAX_ATTEMPTS} attempts; "
        f"errors recorded in {error_log}"
    )
