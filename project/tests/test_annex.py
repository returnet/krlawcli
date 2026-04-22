import importlib
from unittest.mock import MagicMock

import pytest

from project.core.exceptions import LawNotFoundError
from project.law.models import LawInfo


def test_fetch_annex_uses_pdf_url_to_populate_text():
    annex_module = importlib.import_module("project.law.annex")
    mock_client = MagicMock()
    mock_client.get_bytes.return_value = b"%PDF-1.4 test"
    info = LawInfo(law_name="근로기준법", lsi_seq="265959")
    info.chr_cls_cd = "010202"
    info.annexes = [
        annex_module.Annex(
            seq="17667641",
            kind="별표",
            number="1",
            title="신체장해등급과 재해보상표(제80조 관련)",
            pdf_url="https://www.law.go.kr/LSW/flDownload.do?flSeq=156820461&bylClsCd=110201",
        )
    ]

    with pytest.MonkeyPatch().context() as mp:
        mp.setattr(annex_module, "resolve_lsi_seq", lambda name, client: "265959")
        mp.setattr(annex_module, "fetch_law_info", lambda seq, client: info)
        mp.setattr(annex_module, "_extract_pdf_text", lambda _: "제1급 1,340일분")
        result = annex_module.fetch_annex("근로기준법", "별표 1", mock_client)

    assert result.text == "제1급 1,340일분"
    mock_client.get_bytes.assert_called_once()


def test_fetch_annex_raises_when_missing():
    annex_module = importlib.import_module("project.law.annex")
    mock_client = MagicMock()
    info = LawInfo(law_name="근로기준법", lsi_seq="265959")
    info.chr_cls_cd = "010202"
    info.annexes = []

    with pytest.MonkeyPatch().context() as mp:
        mp.setattr(annex_module, "resolve_lsi_seq", lambda name, client: "265959")
        mp.setattr(annex_module, "fetch_law_info", lambda seq, client: info)
        with pytest.raises(LawNotFoundError):
            annex_module.fetch_annex("근로기준법", "별표 1", mock_client)


def test_extract_pdf_text_prefers_pdftotext():
    annex_module = importlib.import_module("project.law.annex")

    with pytest.MonkeyPatch().context() as mp:
        mp.setattr(
            annex_module.shutil,
            "which",
            lambda _: "/opt/homebrew/bin/pdftotext",
        )
        mp.setattr(
            annex_module,
            "_extract_pdf_text_with_pdftotext",
            lambda _: "pdftotext output",
        )
        mp.setattr(
            annex_module,
            "_extract_pdf_text_with_pypdf",
            lambda _: "pypdf output",
        )
        assert annex_module._extract_pdf_text(b"%PDF-1.4") == "pdftotext output"
