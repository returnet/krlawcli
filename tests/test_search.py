from pathlib import Path

from project.law.search import _parse_search_results

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_search_results_basic():
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_search_results(html)
    assert len(results) >= 1
    names = [r.law_name for r in results]
    assert "형법" in names


def test_parse_search_results_lsi_seq():
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_search_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    assert hyeong.lsi_seq == "61603"


def test_parse_search_results_law_type():
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_search_results(html)
    hyeong = next(r for r in results if r.law_name == "형법")
    assert hyeong.law_type == "법률"


def test_parse_empty_html():
    results = _parse_search_results("<html><body></body></html>")
    assert results == []
