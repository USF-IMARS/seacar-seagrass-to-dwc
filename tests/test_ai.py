"""AI stage: backend selection and model rotation (opencode free models only)."""
import pytest

from seacar_seagrass_to_dwc import ai


def test_default_rotation_is_opencode_free_only(monkeypatch):
    monkeypatch.delenv("OPENCODE_MODEL", raising=False)
    monkeypatch.delenv("OPENCODE_FALLBACK_MODELS", raising=False)

    models = ai._models()

    assert models
    assert all(model.startswith("opencode/") and model.endswith("-free") for model in models)


def test_configured_free_models_are_used_in_order(monkeypatch):
    monkeypatch.setenv("OPENCODE_MODEL", "opencode/tidepool-alpha-free")
    monkeypatch.setenv(
        "OPENCODE_FALLBACK_MODELS", "opencode/deepseek-v4.1-flash-free,opencode/mimo-v2.6-flash-free"
    )

    assert ai._models() == [
        "opencode/tidepool-alpha-free",
        "opencode/deepseek-v4.1-flash-free",
        "opencode/mimo-v2.6-flash-free",
    ]


@pytest.mark.parametrize(
    "model",
    [
        "opencode/gpt-6.2-sol",
        "openrouter/google/gemma-4-31b-it:free",
        "opencode-go/iceman-contributor-free",
        "not-a-model",
    ],
)
def test_non_opencode_free_models_are_rejected(monkeypatch, model):
    monkeypatch.setenv("OPENCODE_MODEL", model)
    monkeypatch.delenv("OPENCODE_FALLBACK_MODELS", raising=False)

    with pytest.raises(ai.AIStageError, match="only uses opencode free models"):
        ai._models()


def test_non_free_fallback_is_rejected(monkeypatch):
    monkeypatch.setenv("OPENCODE_MODEL", "opencode/seaglass-alpha-free")
    monkeypatch.setenv("OPENCODE_FALLBACK_MODELS", "opencode/gpt-6.2-sol")

    with pytest.raises(ai.AIStageError, match="opencode/gpt-6.2-sol"):
        ai._models()


# ------------------------------------------------------------------ backends

def test_default_backend_is_opencode(monkeypatch):
    monkeypatch.delenv("AI_BACKEND", raising=False)
    assert ai.backend().name == "opencode"


def test_unknown_backend_is_rejected(monkeypatch):
    monkeypatch.setenv("AI_BACKEND", "nope")
    with pytest.raises(ai.AIStageError, match="unknown AI_BACKEND"):
        ai.backend()


def test_claude_backend_models(monkeypatch):
    monkeypatch.setenv("AI_BACKEND", "claude")
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)
    monkeypatch.delenv("CLAUDE_FALLBACK_MODELS", raising=False)
    assert ai._models() == [None]  # the CLI's default model
    monkeypatch.setenv("CLAUDE_MODEL", "opus")
    monkeypatch.setenv("CLAUDE_FALLBACK_MODELS", "sonnet")
    assert ai._models() == ["opus", "sonnet"]


@pytest.mark.parametrize("name, new, expected", [
    ("opencode", True, ["opencode", "run", "--auto", "--model", "m", "--title", "S"]),
    ("opencode", False, ["opencode", "run", "--auto", "--model", "m", "--continue"]),
    ("claude", True, ["claude", "-p", "--dangerously-skip-permissions", "--model", "m", "--session-id", "S"]),
    ("claude", False, ["claude", "-p", "--dangerously-skip-permissions", "--model", "m", "--resume", "S"]),
])
def test_backend_commands(monkeypatch, name, new, expected):
    calls = []
    monkeypatch.delenv("OPENCODE_BIN", raising=False)
    monkeypatch.delenv("CLAUDE_BIN", raising=False)
    monkeypatch.setattr(ai.subprocess, "run", lambda args: calls.append(args) or type("R", (), {"returncode": 0}))
    assert ai.BACKENDS[name].run("PROMPT", "m", "S", new) == 0
    assert calls == [expected + ["PROMPT"]]
