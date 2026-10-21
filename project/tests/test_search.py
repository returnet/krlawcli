from pathlib import Path

from project.law.models import ArticleSearchResult
from project.law.search import (
    _parse_article_search_results,
    _parse_law_name_results,
    _parse_total_count,
)

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_search_results_basic():
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_law_name_results(html)
    assert len(results) >= 1
    names = [r.law_name for r in results]
    assert "형법" in names


def test_parse_search_results_lsi_seq():
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_law_name_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    assert hyeong.lsi_seq == "284025"


def test_parse_search_results_dedup():
    """같은 lsiSeq가 두 번 등장하면 한 번만 반환."""
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_law_name_results(html)
    seq_list = [r.lsi_seq for r in results]
    assert len(seq_list) == len(set(seq_list))


def test_parse_search_results_full_law_name():
    """군형법이 '형법'이 아닌 '군형법'으로 정확히 표시되는지 검증."""
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_law_name_results(html)
    gun = next(r for r in results if r.lsi_seq == "235555")
    assert gun.law_name == "군형법"


def test_parse_empty_html():
    results = _parse_law_name_results("<html><body></body></html>")
    assert results == []


def test_parse_total_count():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    count = _parse_total_count(html)
    assert count == 101


def test_parse_total_count_missing():
    assert _parse_total_count("<html><body></body></html>") == 0


def test_parse_article_search_results_basic():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    results = _parse_article_search_results(html)
    assert len(results) == 2
    assert all(isinstance(r, ArticleSearchResult) for r in results)


def test_parse_article_search_results_law_names():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    results = _parse_article_search_results(html)
    names = [r.law_name for r in results]
    assert "형법" in names
    assert "군형법" in names


def test_parse_article_search_results_lsi_seq():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    results = _parse_article_search_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    assert hyeong.lsi_seq == "284025"


def test_parse_article_search_results_matched_articles():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    results = _parse_article_search_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    assert len(hyeong.matched_articles) == 2
    numbers = [m.article_number for m in hyeong.matched_articles]
    assert "제250조" in numbers


def test_parse_article_search_results_article_title():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    results = _parse_article_search_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    art250 = next(m for m in hyeong.matched_articles if m.article_number == "제250조")
    assert "살인" in art250.article_title


def test_invalid_search_arguments_do_not_send_requests():
    from unittest.mock import MagicMock

    import pytest

    from project.core.exceptions import InvalidArgsError
    from project.law.search import search_laws

    client = MagicMock()
    for kwargs in (
        {"query": " "},
        {"max_results": 0},
        {"max_results": -1},
        {"page": 0},
        {"page": -1},
    ):
        with pytest.raises(InvalidArgsError):
            search_laws(client=client, **({"query": "법"} | kwargs))
    client.get.assert_not_called()
    client.post.assert_not_called()
