import random
import re
import time

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from project.core.exceptions import InvalidArgsError
from project.core.http_client import HttpClient
from project.law.models import (
    ArticleMatch,
    ArticleSearchResult,
    SearchResponse,
    SearchResult,
    SearchSection,
)

# Step 1: GET to establish JSESSIONID
_SEARCH_PAGE_URL = "https://www.law.go.kr/LSW/lsSc.do"
# Step 2: POST to get actual search results (requires JSESSIONID + PCID cookie)
_SEARCH_LIST_URL = "https://www.law.go.kr/LSW/lsScListR.do"
_SEARCH_LIST_PARAMS = {"menuId": "1", "subMenuId": "15", "tabMenuId": "81"}
_LAW_GO_KR_DOMAIN = "www.law.go.kr"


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
    # Step 1: GET to establish JSESSIONID cookie
    client.get(
        _SEARCH_PAGE_URL, params={"query": query, "menuId": "1"}, use_cache=False
    )

    # Step 2: set PCID cookie (JS-generated ID; server requires its presence)
    pcid = str(int(time.time() * 1000)) + str(  # noqa: E501
        random.randint(1_000_000_000, 9_999_999_999)
    )
    client.set_cookie("PCID", pcid, domain=_LAW_GO_KR_DOMAIN)

    # Step 3: POST AJAX endpoint that returns actual HTML fragment
    outmax = min(max_results, 100)
    base_data = {
        "q": query,
        "outmax": str(outmax),
        "pg": str(page),
        "section": section.value,
        "lsiSeq": "0",
    }

    if section == SearchSection.LAW_NAME:
        base_data.update({"p18": "0", "p19": "1,3", "lsType": "null", "p9": "2,4"})
    else:
        base_data.update({"p2": "2,3", "lsAstMode": "1"})

    html = client.post(
        _SEARCH_LIST_URL,
        params=_SEARCH_LIST_PARAMS,
        data=base_data,
        headers={"X-Requested-With": "XMLHttpRequest"},
    )

    total_count = _parse_total_count(html)

    if section == SearchSection.LAW_NAME:
        results = _parse_law_name_results(html)[:max_results]
    else:
        results = _parse_article_search_results(html)[:max_results]

    return SearchResponse(
        results=results,
        total_count=total_count,
        page=page,
        has_next=(page * outmax) < total_count,
    )


def _parse_total_count(html: str) -> int:
    """#readNumDiv strong에서 총 건수 추출."""
    tree = HTMLParser(html)
    strong = tree.css_first("#readNumDiv strong")
    if not strong:
        return 0
    text = strong.text(strip=True).replace(",", "")
    try:
        return int(text)
    except ValueError:
        return 0


def _parse_law_name_results(html: str) -> list[SearchResult]:
    tree = HTMLParser(html)
    results = []

    # Live response wraps in #list_listR; fixtures use the inner ul directly
    items = tree.css("#list_listR ul.left_list_bx li, ul.left_list_bx li")

    for item in items:
        a = item.css_first("a[onclick*='lsViewWideAll']")
        if not a:
            continue

        onclick = a.attributes.get("onclick", "")
        lsi_seq = _extract_lsi_seq_from_lsview(onclick)
        if not lsi_seq:
            continue

        # 법령명: title 속성에 전체 이름이 있으므로 우선 사용
        # (strong.tbl_tx_type은 검색 키워드 일치 부분만 포함 — 군형법 → "형법" 오추출)
        title = a.attributes.get("title", "")
        law_name = title.split("\n")[0].strip()
        if not law_name:
            # fallback: span.tx에서 번호 제거한 전체 텍스트
            tx = item.css_first("span.tx")
            if tx:
                law_name = re.sub(r"^\d+\.\s*", "", tx.text(strip=True))

        if not law_name:
            continue

        # 중복 lsiSeq 제거 (연혁 버전 중복 방지)
        if any(r.lsi_seq == lsi_seq for r in results):
            continue

        results.append(
            SearchResult(law_name=law_name, lsi_seq=lsi_seq, law_type="법령")
        )

    return results


def _parse_article_search_results(html: str) -> list[ArticleSearchResult]:
    """joBody/joTtl 검색 결과 HTML 파싱."""
    tree = HTMLParser(html)
    results = []

    items = tree.css("li.left_li")

    for item in items:
        # fLsListView에서 lsiSeq (2번째 인자) 추출
        a = item.css_first("a[onclick*='fLsListView']")
        if not a:
            continue

        onclick = a.attributes.get("onclick", "")
        lsi_seq = _extract_lsi_seq_from_flslistview(onclick)
        if not lsi_seq:
            continue

        # 법령명: title 속성 첫 줄만 사용 (이후 줄은 시행일/법률번호 정보)
        law_name = a.attributes.get("title", "").split("\n")[0].strip()
        if not law_name:
            tx = item.css_first("span.tx")
            if tx:
                law_name = re.sub(r"^\d+\.\s*", "", tx.text(strip=True))
        if not law_name:
            continue

        # 매칭된 조문 목록
        matched_articles: list[ArticleMatch] = []
        for dd_a in item.css("dl.dep02 dd a"):
            raw = dd_a.text(strip=True)
            article_number, article_title = _parse_article_text(raw)
            if article_number:
                matched_articles.append(
                    ArticleMatch(
                        article_number=article_number,
                        article_title=article_title,
                    )
                )

        results.append(
            ArticleSearchResult(
                law_name=law_name,
                lsi_seq=lsi_seq,
                law_type="법령",
                matched_articles=matched_articles,
            )
        )

    return results


def _parse_article_text(text: str) -> tuple[str, str]:
    """'1. 제2조 정의' 또는 '1. 제2조(정의)' → ('제2조', '정의')."""
    clean = re.sub(r"^\d+\.\s*", "", text.strip())
    m = re.match(r"(제\d+조(?:의\d+)?)\s*[\(（]?\s*(.*?)[\)）]?\s*$", clean)
    if m:
        article_number = m.group(1)
        article_title = m.group(2).strip().strip("()（）")
        return article_number, article_title
    return "", ""


def _extract_lsi_seq_from_lsview(onclick: str) -> str:
    """lsViewWideAll('284025', ...) 에서 첫 번째 인자(lsiSeq) 추출."""
    match = re.search(r"lsViewWideAll\s*\(\s*['\"](\d+)['\"]", onclick)
    return match.group(1) if match else ""


def _extract_lsi_seq_from_flslistview(onclick: str) -> str:
    """fLsListView('id', 'LSISEQ', ...) 에서 두 번째 인자(lsiSeq) 추출."""
    match = re.search(
        r"fLsListView\s*\(\s*['\"][^'\"]*['\"]\s*,\s*['\"](\d+)['\"]", onclick
    )
    return match.group(1) if match else ""
