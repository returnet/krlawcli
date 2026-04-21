from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]


def test_klaw_ps1_bootstraps_uv_with_winget():
    script = (ROOT_DIR / "script" / "klaw.ps1").read_text(encoding="utf-8")

    assert "winget install astral-sh.uv" in script
    assert "Get-Command uv" in script
