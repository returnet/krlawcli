from pathlib import Path
from unittest.mock import MagicMock

import pytest

from project.core.exceptions import InvalidArgsError, NetworkError, ParseError
from project.law.models import SearchResponse, SearchResult, SearchSection
from project.law.resolver import resolve_lsi_seq
from project.law.search import (
    _parse_article_search_results,
    _parse_law_name_results,
    _parse_total_count,
    search_laws,
)

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _fixture(name: str) -> str:
    return (FIXTURE_DIR / name).read_text()


def _row(seq: str, effective: str, current: str, name: str = "근로기준법") -> str:
    return (
        '<tr><td class="tit"><a onclick="lawInfoPop('
        f"'{seq}','20260609','21784', '{effective}', '{current}' ,'0','','','','')"
        f'">{name}</a></td><td class="2"><p>법률</p></td></tr>'
    )


def _page(rows: str, total: int) -> str:
    return (
        f'<p id="totCnt">총 <span> {total} </span>건</p>'
        f'<div class="listTable"><table><tbody>{rows}</tbody></table></div>'
    )


def test_parse_law_name_results():
    results = _parse_law_name_results(_fixture("search_results.html"))
    assert len(results) == 7
    first = results[0]
    assert first.to_dict() == {
        "law_name": "형법",
        "lsi_seq": "290185",
        "law_type": "법률",
        "effective_date": "20261002",
        "is_current": True,
    }
    # 검색어 강조 태그가 있어도 전체 이름을 유지한다.
    assert next(r for r in results if r.lsi_seq == "235555").law_name == "군형법"


@pytest.mark.parametrize("order", [("Y", "N"), ("N", "Y")])
def test_duplicate_lsi_seq_prefers_current_version(order):
    dates = {"Y": "20261210", "N": "20270610"}
    html = _page("".join(_row("286771", dates[c], c) for c in order), 2)
    results = _parse_law_name_results(html)
    assert [(r.effective_date, r.is_current) for r in results] == [("20261210", True)]


def test_parse_total_count():
    assert _parse_total_count(_fixture("search_results_jobody.html")) == 254
    assert _parse_total_count(_page("", 5).replace(" 5 ", " 5,217 ")) == 5217


def test_error_page_and_unknown_layout_are_not_empty_results():
    with pytest.raises(NetworkError):
        _parse_total_count('<div id="error500"></div>')
    with pytest.raises(ParseError):
        _parse_total_count("<html><body></body></html>")


def test_parse_article_body_results_include_annexes():
    results = _parse_article_search_results(_fixture("search_results_jobody.html"))
    assert [r.lsi_seq for r in results] == ["290167", "284519", "277917"]
    assert results[0].law_name.endswith("특별법 시행령")
    assert results[0].law_type == "대통령령"
    assert [m.article_number for m in results[0].matched_articles] == [
        "서식 1",
        "서식 4",
        "서식 7",
    ]
    article = results[1].matched_articles[0]
    assert article.article_number == "제6조"
    assert article.article_title == "기능등급증명서의 정정 신청"


def test_parse_article_title_results_split_versions():
    results = _parse_article_search_results(_fixture("search_results_jottl.html"))
    assert [(r.lsi_seq, r.effective_date, r.is_current) for r in results[:3]] == [
        ("285279", "20270101", False),
        ("286771", "20261210", True),
        ("286771", "20270610", False),
    ]
    assert results[1].law_name == "근로기준법"
    matches = {m.article_number: m.article_title for m in results[1].matched_articles}
    assert matches["제56조"] == "연장ㆍ야간 및 휴일 근로"


@pytest.mark.parametrize(
    "section,tab",
    [
        (SearchSection.LAW_NAME, ("1", "81")),
        (SearchSection.ARTICLE_BODY, ("3", "85")),
        (SearchSection.ARTICLE_TITLE, ("4", "87")),
    ],
)
def test_search_requests_section_tab(section, tab):
    client = MagicMock()
    client.get.return_value = _page("", 0)
    response = search_laws("법", client, max_results=500, section=section, page=2)
    params = client.get.call_args.kwargs["params"]
    assert (params["tabMenuIdx"], params["tabMenuId"]) == tab
    assert (params["outmax"], params["pg"]) == ("100", "2")
    assert response.results == [] and not response.has_next


def test_search_rejects_unparseable_nonempty_page():
    client = MagicMock()
    client.get.return_value = _page("", 3)
    with pytest.raises(ParseError):
        search_laws("법", client)
    # 마지막 페이지를 넘어간 빈 목록은 정상이다.
    assert search_laws("법", client, page=2).results == []


def test_resolver_prefers_current_over_pending(monkeypatch):
    pending = SearchResult("근로기준법", "285279", "법률", "20270101", False)
    current = SearchResult("근로기준법", "286771", "법률", "20261210", True)
    monkeypatch.setattr(
        "project.law.resolver.search_laws",
        lambda *_, **__: SearchResponse([pending, current], 2, 1, False),
    )
    assert resolve_lsi_seq("근로기준법", MagicMock()) == "286771"


def test_invalid_search_arguments_do_not_send_requests():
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
