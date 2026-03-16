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
    assert hyeong.lsi_seq == "284025"


def test_parse_search_results_dedup():
    """같은 lsiSeq가 두 번 등장하면 한 번만 반환."""
    html = (FIXTURE_DIR / "search_results.html").read_text()
    results = _parse_search_results(html)
    seq_list = [r.lsi_seq for r in results]
    assert len(seq_list) == len(set(seq_list))


def test_parse_empty_html():
    results = _parse_search_results("<html><body></body></html>")
    assert results == []
