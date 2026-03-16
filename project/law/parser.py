import re

from selectolax.parser import HTMLParser

from project.core.exceptions import ParseError
from project.core.http_client import HttpClient
from project.law.models import Article, LawInfo

_LAW_INFO_URL = "https://www.law.go.kr/LSW/lsInfoP.do"
_LAW_CONTENT_URL = "https://www.law.go.kr/LSW/lsRvsDocInfoR.do"


def fetch_law_info(lsi_seq: str, client: HttpClient) -> LawInfo:
    """lsiSeq로 법령 정보 조회."""
    params = {"lsiSeq": lsi_seq, "ancYnChk": "0"}
    html = client.get(_LAW_INFO_URL, params=params)
    return parse_law_html(html, lsi_seq)


def parse_law_html(html: str, lsi_seq: str) -> LawInfo:
    """HTML에서 LawInfo 파싱."""
    tree = HTMLParser(html)

    law_name = _extract_law_name(tree)
    articles = _extract_articles(tree)
    full_text = _extract_full_text(tree)

    if not law_name:
        raise ParseError(f"법령 이름을 파싱할 수 없습니다. lsiSeq={lsi_seq}")

    return LawInfo(
        law_name=law_name,
        lsi_seq=lsi_seq,
        articles=articles,
        full_text=full_text,
    )


def _extract_law_name(tree: HTMLParser) -> str:
    # 여러 CSS 선택자 시도 (law.go.kr DOM 변경 대응)
    selectors = [
        "div#conTop h2",
        "div#conTop .title",
        "h1.law_title",
        ".law_nm",
        "title",
    ]
    for sel in selectors:
        el = tree.css_first(sel)
        if el:
            text = el.text(strip=True)
            if text:
                # <title> 태그에서 사이트명 제거
                if sel == "title":
                    text = re.sub(r"\s*[-|]\s*국가법령정보센터.*$", "", text).strip()
                return text
    return ""


def _extract_articles(tree: HTMLParser) -> list[Article]:
    articles = []

    # law.go.kr 조문 구조: div#conScroll 내부의 조문 테이블
    content_div = tree.css_first("div#conScroll") or tree.css_first("div.law_content")

    if content_div:
        articles = _parse_articles_from_content(content_div.html or "")
    else:
        # 전체 HTML에서 조문 패턴 탐색
        articles = _parse_articles_from_content(tree.html or "")

    return articles


def _parse_articles_from_content(html: str) -> list[Article]:
    articles = []
    tree = HTMLParser(html)

    # 조문 패턴: 제N조(제목) 본문
    # law.go.kr는 다양한 구조를 가질 수 있음

    # 방법 1: table tbody tr 구조
    rows = tree.css("table tbody tr")
    if rows:
        for row in rows:
            cells = row.css("td")
            if len(cells) >= 2:
                article_num = cells[0].text(strip=True)
                article_text = cells[1].text(strip=True)
                if re.match(r"제\d+조", article_num):
                    title_match = re.match(r"\(([^)]+)\)", article_text)
                    title = title_match.group(1) if title_match else ""
                    body = (
                        article_text[len(title_match.group(0)) :].strip()
                        if title_match
                        else article_text
                    )
                    articles.append(Article(number=article_num, title=title, text=body))
        if articles:
            return articles

    # 방법 2: 텍스트에서 조문 패턴 추출
    full_text = tree.body.text(separator="\n") if tree.body else ""
    articles = _parse_articles_from_text(full_text)
    return articles


def _parse_articles_from_text(text: str) -> list[Article]:
    articles = []
    # 패턴: 제N조(제목) 또는 제N조의N(제목)
    pattern = re.compile(
        r"(제\d+조(?:의\d+)?)\s*(?:[\(（]([^)\）]+)[\)）])?\s*((?:(?!제\d+조).)+)",
        re.DOTALL,
    )
    for match in pattern.finditer(text):
        number = match.group(1).strip()
        title = match.group(2).strip() if match.group(2) else ""
        body = re.sub(r"\s+", " ", match.group(3)).strip()
        if body:
            articles.append(Article(number=number, title=title, text=body))
    return articles


def _extract_full_text(tree: HTMLParser) -> str:
    content = tree.css_first("div#conScroll") or tree.css_first("div.law_content")
    if content:
        return content.text(strip=True, separator="\n")
    return ""
