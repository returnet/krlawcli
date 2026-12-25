import re
import time
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from project.core.exceptions import NetworkError, ParseError
from project.core.http_client import HttpClient
from project.law.models import Annex, Article, LawInfo

_LAW_INFO_URL = "https://www.law.go.kr/LSW/lsInfoP.do"
_LAW_BODY_URL = "https://www.law.go.kr/LSW/lsInfoR.do"
_LAW_BASE_URL = "https://www.law.go.kr/LSW/"
_BODY_RETRY_DELAYS = [2, 5, 10]


def fetch_law_info(lsi_seq: str, client: HttpClient) -> LawInfo:
    """lsiSeq로 법령 정보 조회 (2-step: meta GET → body POST)."""
    # Step 1: GET meta page to establish session and extract hidden inputs
    meta_html = client.get(
        _LAW_INFO_URL, params={"lsiSeq": lsi_seq, "ancYnChk": "0"}, use_cache=False
    )
    meta = _extract_meta(meta_html, lsi_seq)

    post_data = {
        "lsiSeq": lsi_seq,
        "lsId": meta["lsId"],
        "lsNm": meta["lsNm"],
        "ancYd": meta["ancYd"],
        "ancNo": meta["ancNo"],
        "efYd": meta["efYd"],
        "chrClsCd": meta["chrClsCd"],
        "ancYnChk": "0",
        "efYn": "Y",
        "joNo": "",
        "joBrNo": "",
        "docCls": "",
        "netPrivateYn": "N",
        "joChgYn": "",
        "nwJoYnInfo": "Y",
        "updateMode": "lsBdy",
    }

    # Step 2: POST body endpoint — retry on server error page
    for attempt, delay in enumerate([0] + _BODY_RETRY_DELAYS):
        if delay:
            time.sleep(delay)
        body_html = client.post(_LAW_BODY_URL, data=post_data)
        if not _is_error_page(body_html):
            break
        if attempt == len(_BODY_RETRY_DELAYS):
            raise NetworkError(
                f"서버 과부하로 법령 본문을 가져올 수 없습니다. lsiSeq={lsi_seq}. "
                "잠시 후 다시 시도하세요."
            )

    if HTMLParser(body_html).css_first("#conScroll") is None:
        raise ParseError(
            f"법령 본문을 찾을 수 없습니다. lsiSeq={lsi_seq}. 사이트 구조를 확인하세요."
        )
    return parse_law_html(body_html, lsi_seq, law_name=meta["lsNm"])


def _is_error_page(html: str) -> bool:
    """서버 과부하 에러 페이지(#error500) 여부 확인."""
    return HTMLParser(html).css_first("#error500") is not None


def _extract_meta(html: str, lsi_seq: str) -> dict:
    """lsInfoP.do HTML에서 lsInfoR.do POST에 필요한 hidden input 값 추출."""
    tree = HTMLParser(html)

    def _val(id_: str) -> str:
        # Inputs use id= (not name=) on this page
        el = tree.css_first(f"input[id='{id_}']") or tree.css_first(
            f"input[name='{id_}']"
        )
        if el is None:
            return ""
        v = el.attributes.get("value") or ""
        return v if v != "None" else ""

    anc_yd = _val("ancYd")
    meta = {
        "lsId": _val("lsId"),
        "lsNm": _val("lsNm"),
        "ancYd": anc_yd,
        "ancNo": _val("ancNo"),
        "chrClsCd": _val("lsBdyChrCls") or _val("chrClsCd"),
        # 시행일이 틀리면 본문 조회가 실패한다. 공포일은 최후의 대안이다.
        "efYd": _val("frm_efYd") or anc_yd,
    }
    if not meta["lsId"]:
        raise ParseError(f"법령 메타 정보를 찾을 수 없습니다. lsiSeq={lsi_seq}")
    return meta


def parse_law_html(html: str, lsi_seq: str, law_name: str = "") -> LawInfo:
    """HTML에서 LawInfo 파싱."""
    tree = HTMLParser(html)

    if not law_name:
        law_name = _extract_law_name(tree)
    articles = _extract_articles(tree)
    annexes = _extract_annexes(tree)
    full_text = _extract_full_text(tree)
    chr_cls_cd = _extract_chr_cls_cd(tree)

    if not law_name:
        raise ParseError(f"법령 이름을 파싱할 수 없습니다. lsiSeq={lsi_seq}")

    return LawInfo(
        law_name=law_name,
        lsi_seq=lsi_seq,
        articles=articles,
        annexes=annexes,
        full_text=full_text,
        chr_cls_cd=chr_cls_cd,
    )


def _extract_law_name(tree: HTMLParser) -> str:
    # 실제 DOM: #conTop h2
    el = tree.css_first("#conTop h2")
    if el:
        return el.text(strip=True)
    # 폴백
    for sel in ["h1.law_title", ".law_nm", "title"]:
        el = tree.css_first(sel)
        if el:
            text = el.text(strip=True)
            if sel == "title":
                text = re.sub(r"\s*[-|]\s*국가법령정보센터.*$", "", text).strip()
            if text:
                return text
    return ""


def _extract_articles(tree: HTMLParser) -> list[Article]:
    articles = []

    # 실제 DOM: #conScroll div.pgroup div.lawcon
    pgroups = tree.css("#conScroll div.pgroup")
    for pgroup in pgroups:
        lawcon = pgroup.css_first("div.lawcon")
        if not lawcon:
            continue

        # 조문번호+제목: span.bl label → "제1조(범죄의 성립과 처벌)"
        label_el = lawcon.css_first("span.bl label")
        if not label_el:
            continue
        label_text = label_el.text(strip=True)

        number, title = _parse_label(label_text)
        if not number:
            continue

        # 조문 본문: p.pty1_p4 텍스트 (label 이후 텍스트 포함)
        text = _extract_article_text(lawcon)

        articles.append(Article(number=number, title=title, text=text))

    return articles


def _extract_annexes(tree: HTMLParser) -> list[Annex]:
    annexes = []
    seen: set[str] = set()

    for cover in tree.css("#conScroll span.pcf_cover"):
        title_link = None
        for link in cover.css("a[onclick*='bylInfoDiv']"):
            text = " ".join(link.text(strip=True).split())
            if text:
                title_link = link
                break
        if title_link is None:
            continue

        onclick = title_link.attributes.get("onclick") or ""
        match = re.search(r"bylInfoDiv\('(\d+)'\)", onclick)
        if not match:
            continue

        seq = match.group(1)
        if seq in seen:
            continue
        seen.add(seq)

        raw_title = " ".join(title_link.text(strip=True).split())
        kind, number, title = _parse_annex_title(raw_title)

        item = cover.parent
        pdf_url = ""
        hwp_url = ""
        hwpx_url = ""
        brf_url = ""
        share_url = ""

        if item is not None:
            for link in cover.css("a[href*='flDownload.do']"):
                href = link.attributes.get("href") or ""
                abs_url = urljoin(_LAW_BASE_URL, href)
                img = link.css_first("img")
                alt = (img.attributes.get("alt") if img else "") or ""
                if "flExt=hwpx" in href:
                    hwpx_url = abs_url
                elif "PDF" in alt.upper():
                    pdf_url = abs_url
                elif "점자" in alt:
                    brf_url = abs_url
                else:
                    hwp_url = abs_url

            textarea = item.css_first("textarea")
            if textarea:
                share_url = " ".join(textarea.text(strip=True).split())

        if not share_url:
            viewer = cover.css_first("a[onclick*='lsBylInfoPLinkR.do']")
            onclick = (viewer.attributes.get("onclick") or "") if viewer else ""
            viewer_match = re.search(r"'(lsBylInfoPLinkR\.do[^']*)'", onclick)
            if viewer_match:
                share_url = urljoin(_LAW_BASE_URL, viewer_match.group(1))

        annexes.append(
            Annex(
                seq=seq,
                kind=kind,
                number=number,
                title=title,
                pdf_url=pdf_url,
                hwp_url=hwp_url,
                hwpx_url=hwpx_url,
                brf_url=brf_url,
                share_url=share_url,
            )
        )

    return annexes


def _parse_label(label: str) -> tuple[str, str]:
    """'제1조(범죄의 성립과 처벌)' → ('제1조', '범죄의 성립과 처벌')"""
    match = re.match(r"(제\d+조(?:의\d+)?)\s*(?:[（(]([^)）]+)[)）])?", label)
    if not match:
        return "", ""
    number = match.group(1)
    title = match.group(2) or ""
    return number, title


def _parse_annex_title(raw_title: str) -> tuple[str, str, str]:
    match = re.match(r"^\[\s*([^\]\d]+?)\s*(\d*)\s*\]\s*(.+)$", raw_title)
    if not match:
        return "별표", "", raw_title.strip()
    kind = match.group(1).strip()
    number = match.group(2).strip()
    title = match.group(3).strip()
    return kind, number, title


def _extract_article_text(lawcon: object) -> str:
    """lawcon div에서 조문 본문 텍스트 추출."""
    lines = []
    for p in lawcon.css("p.pty1_p4, p.pty1_de2_1, p.pty1_de2, p.pty1_de2h"):
        # sfon(개정이력) 클래스는 제외
        sfon = p.css_first("span.sfon")
        if sfon:
            # 개정이력 단락 건너뜀
            if p.text(strip=True) == sfon.text(strip=True):
                continue
        text = p.text(strip=True)
        # label 텍스트 제거 (조문번호+제목 부분)
        label_el = p.css_first("span.bl label")
        if label_el:
            label_text = label_el.text(strip=True)
            text = text.replace(label_text, "", 1).strip()
        # 체크박스 value 텍스트 등 불필요한 앞부분 제거
        text = re.sub(r"^\d+:\d+:\d+:\d+\s*", "", text)
        if text:
            lines.append(text)
    return " ".join(lines)


def _extract_full_text(tree: HTMLParser) -> str:
    content = tree.css_first("#conScroll")
    if content:
        return content.text(strip=True, separator="\n")
    return ""


def _extract_chr_cls_cd(tree: HTMLParser) -> str:
    el = tree.css_first("input#lsBdyChrCls") or tree.css_first("input[name='chrClsCd']")
    if el is None:
        return ""
    return (el.attributes.get("value") or "").strip()
