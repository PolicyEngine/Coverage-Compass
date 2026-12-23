"""Made-up households give the results the deployed API gave on 2026-12-23.

These need the versions in requirements.txt, which are the ones it runs.
"""

import json
from importlib.metadata import version
from pathlib import Path

import pytest

import modal_app

CASES = json.loads(Path(__file__).with_name("deployed_results.json").read_text())


def test_the_model_is_the_deployed_one():
    assert version("policyengine-us") == "1.691.3"


def assert_same(result, saved, where=""):
    if isinstance(saved, dict):
        assert result.keys() == saved.keys(), where
        for key in saved:
            assert_same(result[key], saved[key], f"{where}/{key}")
    elif isinstance(saved, list):
        assert len(result) == len(saved), where
        for index, value in enumerate(saved):
            assert_same(result[index], value, f"{where}/{index}")
    else:
        assert result == pytest.approx(saved, rel=1e-6, abs=0.01), where


@pytest.mark.parametrize("case", CASES)
def test_results_match_the_deployed_api(case, monkeypatch):
    monkeypatch.setattr(modal_app, "cache", {})
    result = json.loads(json.dumps(modal_app.simulate.local(case["request"])))
    assert_same(result, case["response"])
