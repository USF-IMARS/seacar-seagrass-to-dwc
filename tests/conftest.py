"""Keep the test suite offline: OBIS / WoRMS / TDWG lookups in qc.py fail fast."""
import pytest

from seacar_seagrass_to_dwc import qc


@pytest.fixture(autouse=True)
def _offline_qc(monkeypatch):
    def offline(*args, **kwargs):
        raise ConnectionError("tests run offline")

    monkeypatch.setattr(qc, "_post_json", offline)
    monkeypatch.setattr(qc, "_get_json", offline)
    monkeypatch.setattr(qc, "_get_text", offline)
