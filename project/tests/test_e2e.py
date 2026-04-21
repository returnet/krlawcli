"""
E2E 테스트: script/klaw를 직접 실행.
live 마크: 네트워크 필요.
"""
import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent.parent / "script" / "klaw"


@pytest.mark.live
def test_script_klaw_help():
    result = subprocess.run([str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "klaw" in result.stdout.lower() or "법령" in result.stdout


@pytest.mark.live
def test_script_klaw_search_json():
    result = subprocess.run(
        [str(SCRIPT), "search", "형법", "--json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert "results" in data
    assert any("형법" in item.get("law_name", "") for item in data["results"])


@pytest.mark.live
def test_script_klaw_annex_json():
    result = subprocess.run(
        [str(SCRIPT), "annex", "근로기준법", "--json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["law_name"] == "근로기준법"
    assert len(data["annexes"]) > 0


@pytest.mark.live
def test_script_klaw_annex_detail_json():
    result = subprocess.run(
        [str(SCRIPT), "annex", "근로기준법", "신체장해등급", "--json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["kind"] == "별표"
    assert "제1급" in data["text"]
