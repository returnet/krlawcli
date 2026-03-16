import random
import re
import time

from selectolax.parser import HTMLParser

from project.core.http_client import HttpClient
from project.law.models import SearchResult

# Step 1: GET to establish JSESSIONID
_SEARCH_PAGE_URL = "https://www.law.go.kr/LSW/lsSc.do"
# Step 2: POST to get actual search results (requires JSESSIONID + PCID cookie)
_SEARCH_LIST_URL = "https://www.law.go.kr/LSW/lsScListR.do"
_SEARCH_LIST_PARAMS = {"menuId": "1", "subMenuId": "15", "tabMenuId": "81"}
_LAW_GO_KR_DOMAIN = "www.law.go.kr"


def search_laws(
    query: str, client: HttpClient, max_results: int = 20
) -> list[SearchResult]:
    """law.go.kr에서 법령 검색 후 SearchResult 목록 반환."""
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
    html = client.post(
        _SEARCH_LIST_URL,
        params=_SEARCH_LIST_PARAMS,
        data={
            "q": query,
            "outmax": str(max_results * 3),  # over-fetch to allow dedup
            "p18": "0",
            "p19": "1,3",
            "pg": "1",
            "lsType": "null",
            "section": "lawNm",
            "lsiSeq": "0",
            "p9": "2,4",
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    return _parse_search_results(html)[:max_results]


def _parse_search_results(html: str) -> list[SearchResult]:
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

        # 법령명: strong.tbl_tx_type 우선, 없으면 title 속성 첫 줄
        name_el = item.css_first("strong.tbl_tx_type")
        if name_el:
            law_name = name_el.text(strip=True)
        else:
            title = a.attributes.get("title", "")
            law_name = title.split("\n")[0].strip()

        if not law_name:
            continue

        # 중복 lsiSeq 제거 (연혁 버전 중복 방지)
        if any(r.lsi_seq == lsi_seq for r in results):
            continue

        results.append(
            SearchResult(law_name=law_name, lsi_seq=lsi_seq, law_type="법령")
        )

    return results


def _extract_lsi_seq_from_lsview(onclick: str) -> str:
    """lsViewWideAll('284025', ...) 에서 첫 번째 인자(lsiSeq) 추출."""
    match = re.search(r"lsViewWideAll\s*\(\s*['\"](\d+)['\"]", onclick)
    return match.group(1) if match else ""
