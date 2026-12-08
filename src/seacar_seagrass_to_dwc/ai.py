"""Run the transformation prompt through an agent CLI and enforce the output
contract.

Two backends, picked with AI_BACKEND (default ``opencode``):

- ``opencode``: `opencode run --auto --model M --title <title> "<prompt>"`,
  rotating through opencode's free models (OPENCODE_MODEL /
  OPENCODE_FALLBACK_MODELS may reorder or narrow them; paid ids are rejected).
- ``claude``: `claude -p --dangerously-skip-permissions [--model M]
  --session-id <uuid> "<prompt>"`, using the CLI's default model unless
  CLAUDE_MODEL / CLAUDE_FALLBACK_MODELS name others.

Flow per dataset (one agent session per model, so it keeps its context):

1. render prompts/transformation.md's placeholders for this dataset
2. start a session with the prompt
3. check the output contract: every expected file exists, the three tables
   parse with exactly the contract columns, keys are unique, joins are valid,
   and profile.json carries its required keys
4. on missing outputs or contract failures, continue the same session with the
   failure text as a nudge, up to MAX_ATTEMPTS, then rotate to the next model

Everything here is the automation wrapper -- the judgment lives in the prompt
(prompts/transformation.md) and the contract (contract.py / docs/dwc-target.md).
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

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


def _requested(model_var: str, fallback_var: str) -> list[str]:
    """Model ids from <X>_MODEL then <X>_FALLBACK_MODELS, in order, deduplicated."""
    requested = [os.environ[model_var]] if os.environ.get(model_var) else []
    requested += os.environ.get(fallback_var, "").replace(",", " ").split()
    return list(dict.fromkeys(requested))


def _is_free_model(model: str) -> bool:
    return model.startswith("opencode/") and model.endswith("-free")


def _opencode_models() -> list[str]:
    """Only opencode free models. OPENCODE_MODEL / OPENCODE_FALLBACK_MODELS may
    reorder or narrow the rotation; with no override all FREE_MODELS are used."""
    requested = _requested("OPENCODE_MODEL", "OPENCODE_FALLBACK_MODELS")
    invalid = sorted({m for m in requested if not _is_free_model(m)})
    if invalid:
        raise AIStageError(
            "the AI stage only uses opencode free models (opencode/*-free); "
            f"rejected: {', '.join(invalid)}"
        )
    return requested or list(FREE_MODELS)


def _opencode_run(prompt: str, model: str | None, session: str, new: bool) -> int:
    """`opencode run --auto`: a new session titled `session`, or continue the last one."""
    args = [os.environ.get("OPENCODE_BIN", "opencode"), "run", "--auto", "--model", model]
    args += ["--title", session] if new else ["--continue"]
    logger.info("opencode: %s", " ".join(args))
    return subprocess.run(args + [prompt]).returncode


def _claude_models() -> list[str | None]:
    """CLAUDE_MODEL / CLAUDE_FALLBACK_MODELS in order; None = the CLI's default model."""
    return _requested("CLAUDE_MODEL", "CLAUDE_FALLBACK_MODELS") or [None]


def _claude_run(prompt: str, model: str | None, session: str, new: bool) -> int:
    """`claude -p` (headless Claude Code), starting or resuming session id `session`."""
    args = [os.environ.get("CLAUDE_BIN", "claude"), "-p", "--dangerously-skip-permissions"]
    args += ["--model", model] if model else []
    args += ["--session-id", session] if new else ["--resume", session]
    logger.info("claude: %s", " ".join(args))
    return subprocess.run(args + [prompt]).returncode


@dataclass(frozen=True)
class Backend:
    name: str
    models: Callable[[], list]                  # rotation order
    run: Callable[[str, str | None, str, bool], int]  # (prompt, model, session, new) -> exit code
    session: Callable[[str], str]               # dataset id -> new session name/id


BACKENDS = {
    "opencode": Backend("opencode", _opencode_models, _opencode_run,
                        lambda dataset_id: f"seacar-seagrass transform {dataset_id}"),
    "claude": Backend("claude", _claude_models, _claude_run, lambda dataset_id: str(uuid.uuid4())),
}
DEFAULT_BACKEND = "opencode"


def backend() -> Backend:
    """The backend AI_BACKEND names (default opencode)."""
    name = os.environ.get("AI_BACKEND", DEFAULT_BACKEND).strip().lower()
    if name not in BACKENDS:
        raise AIStageError(f"unknown AI_BACKEND {name!r}; choose one of {', '.join(BACKENDS)}")
    return BACKENDS[name]


def _models() -> list:
    return backend().models()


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
        occurrence = contract.read_table(transformation_dir / "output" / "occurrence.csv", contract.OCCURRENCE_COLUMNS,
                                         optional=contract.OCCURRENCE_OPTIONAL_COLUMNS)
        emof = contract.read_table(transformation_dir / "output" / "emof.csv", contract.EMOF_COLUMNS,
                                   optional=contract.EMOF_OPTIONAL_COLUMNS)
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


def _success(attempts: int, model: str | None, warnings: list[str]) -> dict:
    return {"ok": True, "attempts": attempts, "model_used": model, "errors": [], "warnings": warnings}


def run_transform(
    dataset_id: str,
    repo_root: Path,
    transformation_dir: Path | None = None,
    force: bool = False,
) -> dict:
    """Generate (or regenerate) a dataset's transformation via the AI backend.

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
            return {**_success(0, None, []), "skipped": True}

    if not (repo_root / "data" / "raw" / dataset_id).is_dir():
        raise AIStageError(
            f"no fetched data for dataset {dataset_id} under data/raw/{dataset_id} "
            "(run the fetch stage first)"
        )

    prompt = render_prompt(dataset_id, repo_root)
    agent = backend()
    models = agent.models()

    errors: list[str] = []
    warnings: list[str] = []
    for model_index, model in enumerate(models):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            session = agent.session(dataset_id)  # each attempt starts fresh; its nudge resumes it
            logger.info(
                "dataset %s: %s transform attempt %d (model %s, round %d/%d)",
                dataset_id, agent.name, attempt, model or "default", model_index + 1, len(models),
            )
            code = agent.run(prompt, model, session, True)
            errors, warnings = validate_outputs(dataset_id, transformation_dir)
            if not errors and code == 0:
                return _success(attempt, model, warnings)
            if code != 0 and not errors:
                errors = [f"{agent.name} exited with code {code} and produced no valid outputs"]

            nudge = (
                "Your previous run did not satisfy the output contract. Fix and complete it now, "
                "in the same task: write the missing/incorrect files, rerun transform.py, and "
                "re-check every contract requirement before replying. Failures reported:\n- "
                + "\n- ".join(errors[:15])
                + f"\n(This is fix attempt {attempt} of {MAX_ATTEMPTS}.)"
            )
            if attempt < MAX_ATTEMPTS:
                agent.run(nudge, model, session, False)
                errors, warnings = validate_outputs(dataset_id, transformation_dir)
                if not errors:
                    return _success(attempt, model, warnings)
        logger.warning("dataset %s: model %s exhausted; %s", dataset_id, model or "default",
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
