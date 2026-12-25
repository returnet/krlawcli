import re

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from project.core.exceptions import InvalidArgsError, NetworkError, ParseError
from project.core.http_client import HttpClient
from project.law.models import (
    ArticleMatch,
    ArticleSearchResult,
    SearchResponse,
    SearchResult,
    SearchSection,
)

_SEARCH_URL = "https://www.law.go.kr/LSW/lsSc.do"
# 검색 탭: (tabMenuIdx, tabMenuId). 실제 검색 범위는 tabMenuIdx가 결정한다.
_SECTION_TABS = {
    SearchSection.LAW_NAME: ("1", "81"),
    SearchSection.ARTICLE_BODY: ("3", "85"),
    SearchSection.ARTICLE_TITLE: ("4", "87"),
}
# lawInfoPop('lsiSeq', 'ancYd', 'ancNo', 'efYd', 'nwJoYnInfo', ...)
_LAW_INFO_POP = re.compile(
    r"lawInfoPop\(\s*'(\d+)'\s*,\s*'\d*'\s*,\s*'[^']*'\s*,"
    r"\s*'(\d*)'\s*,\s*'([YN]?)'"
)


def search_laws(
    query: str,
    client: HttpClient,
    max_results: int = 20,
    section: SearchSection = SearchSection.LAW_NAME,
    page: int = 1,
) -> SearchResponse:
    """law.go.kr에서 법령 검색 후 SearchResponse 반환."""
    query = query.strip()
    if not query:
        raise InvalidArgsError("검색어를 입력하세요.")
    if max_results < 1 or page < 1:
        raise InvalidArgsError("--max와 --page는 1 이상이어야 합니다.")

    outmax = min(max_results, 100)
    tab_idx, tab_id = _SECTION_TABS[section]
    html = client.get(
        _SEARCH_URL,
        params={
            "menuId": "1",
            "subMenuId": "15",
            "tabMenuId": tab_id,
            "tabMenuIdx": tab_idx,
            "query": query,
            "outmax": str(outmax),
            "pg": str(page),
        },
        use_cache=False,
    )

    total_count = _parse_total_count(html)
    if section == SearchSection.LAW_NAME:
        results = _parse_law_name_results(html)
    else:
        results = _parse_article_search_results(html)
    has_next = page * outmax < total_count
    if not results and (page - 1) * outmax < total_count:
        raise ParseError(
            "검색 결과 목록을 해석할 수 없습니다. 사이트 구조를 확인하세요."
        )

    return SearchResponse(
        results=results,
        total_count=total_count,
        page=page,
        has_next=has_next,
    )


def _parse_total_count(html: str) -> int:
    """#totCnt에서 총 건수 추출. 없으면 결과 0건이 아니라 조회 실패로 처리."""
    tree = HTMLParser(html)
    if tree.css_first("#error500"):
        raise NetworkError("국가법령정보센터가 오류 페이지를 반환했습니다.")
    element = tree.css_first("#totCnt span")
    text = element.text(strip=True).replace(",", "") if element else ""
    if not text.isdigit():
        raise ParseError("검색 건수를 찾을 수 없습니다. 사이트 구조를 확인하세요.")
    return int(text)


def _parse_law_name_results(html: str) -> list[SearchResult]:
    results: dict[str, SearchResult] = {}

    for row in HTMLParser(html).css("div.listTable tbody tr"):
        link = row.css_first("td.tit a[onclick*='lawInfoPop']")
        info = _extract_law_info(link)
        if info is None:
            continue
        lsi_seq, effective_date, is_current = info
        law_name = _clean_text(link)
        if not law_name:
            continue
        # 한 lsiSeq가 시행일별로 여러 번 나오면 현행을 우선한다.
        previous = results.get(lsi_seq)
        if previous and (previous.is_current or not is_current):
            continue
        type_cell = row.css_first("td[class='2']")
        results[lsi_seq] = SearchResult(
            law_name=law_name,
            lsi_seq=lsi_seq,
            law_type=_clean_text(type_cell) or "법령",
            effective_date=effective_date,
            is_current=is_current,
        )

    return list(results.values())


def _parse_article_search_results(html: str) -> list[ArticleSearchResult]:
    """조문내용/조문제목 검색 결과를 법령(시행일)별로 묶는다."""
    results: dict[tuple[str, str], ArticleSearchResult] = {}

    for link in HTMLParser(html).css(
        "div.listTable tbody tr a[title][onclick*='lawInfoPop']"
    ):
        info = _extract_law_info(link)
        if info is None:
            continue
        lsi_seq, effective_date, is_current = info
        # title: "법령명&#13;[시행 ...] [대통령령 제1호, ...]" (&#13;은 문자 그대로 옴)
        title = link.attributes.get("title") or ""
        law_name, _, meta = re.sub(r"&#13;|[\r\n]+", "\n", title).partition("\n")
        law_name = law_name.strip()
        if not law_name:
            continue

        result = results.get((lsi_seq, effective_date))
        if result is None:
            law_type = re.search(r"\[([^\[\]\s]+)\s+제[^\]]*호", meta)
            result = ArticleSearchResult(
                law_name=law_name,
                lsi_seq=lsi_seq,
                law_type=law_type.group(1) if law_type else "법령",
                matched_articles=[],
                effective_date=effective_date,
                is_current=is_current,
            )
            results[(lsi_seq, effective_date)] = result

        raw = _clean_text(link)
        number, article_title = _parse_article_text(raw)
        if not number:
            number, article_title = _parse_annex_text(raw)
        result.matched_articles.append(
            ArticleMatch(article_number=number, article_title=article_title)
        )

    return list(results.values())


def _parse_annex_text(text: str) -> tuple[str, str]:
    """'[별표 1] 제목' → ('별표 1', '제목'). 그 외에는 원문을 제목으로 둔다."""
    match = re.match(r"\[\s*([^\]]+?)\s*\]\s*(.*)$", text)
    return match.groups() if match else ("", text)


def _clean_text(node) -> str:
    return " ".join(node.text().split()) if node else ""


def _parse_article_text(text: str) -> tuple[str, str]:
    """'1. 제2조 정의' 또는 '1. 제2조(정의)' → ('제2조', '정의')."""
    clean = re.sub(r"^\d+\.\s*", "", text.strip())
    m = re.match(r"(제\d+조(?:의\d+)?)\s*[\(（]?\s*(.*?)[\)）]?\s*$", clean)
    if m:
        article_number = m.group(1)
        article_title = m.group(2).strip().strip("()（）")
        return article_number, article_title
    return "", ""


def _extract_law_info(link) -> tuple[str, str, bool] | None:
    """검색 결과 링크에서 (lsiSeq, 시행일 YYYYMMDD, 현행 여부) 추출."""
    onclick = (link.attributes.get("onclick") or "") if link else ""
    match = _LAW_INFO_POP.search(onclick)
    if not match:
        return None
    lsi_seq, effective_date, current = match.groups()
    return lsi_seq, effective_date, current == "Y"
