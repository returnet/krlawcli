import re

from selectolax.parser import HTMLParser

from project.core.http_client import HttpClient
from project.law.models import SearchResult

_SEARCH_URL = "https://www.law.go.kr/LSW/lsScListR.do"


def search_laws(
    query: str, client: HttpClient, max_results: int = 20
) -> list[SearchResult]:
    """law.go.kr에서 법령 검색 후 SearchResult 목록 반환."""
    params = {
        "menuId": "1",
        "query": query,
        "outmax": str(max_results),
        "pg": "1",
        "onHanja": "N",
        "headSe": "1",
        "lsClsCd": "",
        "joNo": "",
    }
    html = client.get(_SEARCH_URL, params=params)
    return _parse_search_results(html)


def _parse_search_results(html: str) -> list[SearchResult]:
    tree = HTMLParser(html)
    results = []

    # law.go.kr 검색 결과: li.result_item 또는 table 구조
    # 실제 DOM 구조에 맞게 여러 패턴 시도
    items = tree.css("ul.result_list li") or tree.css("div.result_list li")

    if items:
        for item in items:
            name_el = item.css_first("a.law_name") or item.css_first("a")
            if not name_el:
                continue
            law_name = name_el.text(strip=True)
            href = name_el.attributes.get("href", "")
            lsi_seq = _extract_lsi_seq(href)
            if not lsi_seq:
                # onclick 속성에서 추출 시도
                onclick = name_el.attributes.get("onclick", "")
                lsi_seq = _extract_lsi_seq_from_onclick(onclick)
            law_type_el = item.css_first("span.law_type") or item.css_first(".type")
            law_type = law_type_el.text(strip=True) if law_type_el else "법령"
            if law_name and lsi_seq:
                results.append(
                    SearchResult(law_name=law_name, lsi_seq=lsi_seq, law_type=law_type)
                )
    else:
        # 대안: JSON 응답 또는 다른 HTML 구조
        results = _parse_search_results_alt(html)

    return results


def _parse_search_results_alt(html: str) -> list[SearchResult]:
    """대안 파싱: law.go.kr의 다른 HTML 구조 대응."""
    tree = HTMLParser(html)
    results = []

    # lsInfoP.do?lsiSeq= 링크를 모두 찾기
    for a in tree.css("a[href*='lsiSeq']"):
        href = a.attributes.get("href", "")
        lsi_seq = _extract_lsi_seq(href)
        if not lsi_seq:
            continue
        law_name = a.text(strip=True)
        if not law_name:
            continue
        # 중복 제거
        if any(r.lsi_seq == lsi_seq for r in results):
            continue
        results.append(
            SearchResult(law_name=law_name, lsi_seq=lsi_seq, law_type="법령")
        )

    if not results:
        # onclick에서 lsiSeq 추출 시도
        for a in tree.css("a[onclick*='lsiSeq']"):
            onclick = a.attributes.get("onclick", "")
            lsi_seq = _extract_lsi_seq_from_onclick(onclick)
            if not lsi_seq:
                continue
            law_name = a.text(strip=True)
            if not law_name:
                continue
            if any(r.lsi_seq == lsi_seq for r in results):
                continue
            results.append(
            SearchResult(law_name=law_name, lsi_seq=lsi_seq, law_type="법령")
        )

    return results


def _extract_lsi_seq(href: str) -> str:
    match = re.search(r"lsiSeq=(\d+)", href)
    return match.group(1) if match else ""


def _extract_lsi_seq_from_onclick(onclick: str) -> str:
    match = re.search(r"lsiSeq['\"]?\s*[:,=]\s*['\"]?(\d+)", onclick)
    return match.group(1) if match else ""
