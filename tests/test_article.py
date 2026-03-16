from unittest.mock import MagicMock

import pytest

from project.core.exceptions import LawNotFoundError
from project.law.article import _normalize_article_number, fetch_article
from project.law.models import Article, LawInfo


def test_normalize_article_number_from_full():
    assert _normalize_article_number("제1조") == "제1조"


def test_normalize_article_number_from_number_only():
    assert _normalize_article_number("1") == "제1조"


def test_normalize_article_number_from_number_jo():
    assert _normalize_article_number("297조") == "제297조"


def test_fetch_article_success():
    mock_client = MagicMock()
    article = Article(
        number="제1조",
        title="범죄의 성립과 처벌",
        text="범죄의 성립과 처벌은 행위시의 법률에 의한다.",
    )
    law_info = LawInfo(law_name="형법", lsi_seq="61603", articles=[article])

    with (
        pytest.MonkeyPatch().context() as mp,
    ):
        import project.law.article as art_module
        mp.setattr(art_module, "resolve_lsi_seq", lambda name, client: "61603")
        mp.setattr(art_module, "fetch_law_info", lambda seq, client: law_info)
        result = fetch_article("형법", "제1조", mock_client)

    assert result.number == "제1조"
    assert "범죄의 성립과 처벌" in result.text or result.title == "범죄의 성립과 처벌"


def test_fetch_article_not_found():
    mock_client = MagicMock()
    law_info = LawInfo(law_name="형법", lsi_seq="61603", articles=[])

    with pytest.MonkeyPatch().context() as mp:
        import project.law.article as art_module
        mp.setattr(art_module, "resolve_lsi_seq", lambda name, client: "61603")
        mp.setattr(art_module, "fetch_law_info", lambda seq, client: law_info)
        with pytest.raises(LawNotFoundError):
            fetch_article("형법", "제999조", mock_client)
