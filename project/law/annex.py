import re
import shutil
import subprocess
import tempfile
from dataclasses import replace
from io import BytesIO

from pypdf import PdfReader
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from project.core.exceptions import LawNotFoundError
from project.core.http_client import HttpClient
from project.law.models import Annex, LawInfo
from project.law.parser import fetch_law_info
from project.law.resolver import resolve_lsi_seq

_ANNEX_CONTENT_URL = "https://www.law.go.kr/LSW/lsBylContentsInfoR.do"
_ANNEX_DOWNLOAD_URL = "https://www.law.go.kr/LSW/flDownload.do"


def fetch_annexes(law_name: str, client: HttpClient) -> LawInfo:
    lsi_seq = resolve_lsi_seq(law_name, client)
    return fetch_law_info(lsi_seq, client)


def fetch_annex(law_name: str, annex_ref: str, client: HttpClient) -> Annex:
    lsi_seq = resolve_lsi_seq(law_name, client)
    info = fetch_law_info(lsi_seq, client)
    annex = _select_annex(info.annexes, annex_ref)
    if annex is None:
        raise LawNotFoundError(f"{law_name}에서 {annex_ref} 별표를 찾을 수 없습니다.")

    if annex.text:
        return annex

    detailed = _ensure_annex_links(annex, info, client)
    if not detailed.pdf_url:
        return detailed

    pdf_bytes = client.get_bytes(detailed.pdf_url)
    return replace(detailed, text=_extract_pdf_text(pdf_bytes))


def _select_annex(annexes: list[Annex], annex_ref: str) -> Annex | None:
    if not annexes:
        return None

    raw_query = annex_ref.strip()
    normalized_query = _normalize_annex_query(raw_query)

    for annex in annexes:
        if annex.seq == raw_query:
            return annex

    candidates = (
        lambda annex: annex.label,
        lambda annex: annex.title,
        lambda annex: f"{annex.label} {annex.title}".strip(),
    )

    for accessor in candidates:
        for annex in annexes:
            if _normalize_annex_query(accessor(annex)) == normalized_query:
                return annex

    for accessor in candidates:
        for annex in annexes:
            if normalized_query and normalized_query in _normalize_annex_query(
                accessor(annex)
            ):
                return annex

    return None


def _normalize_annex_query(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", value).lower()


def _ensure_annex_links(annex: Annex, info: LawInfo, client: HttpClient) -> Annex:
    if annex.pdf_url or annex.hwp_url or annex.hwpx_url:
        return annex
    if not info.chr_cls_cd:
        return annex

    html = client.post(
        _ANNEX_CONTENT_URL,
        data={
            "bylSeq": annex.seq,
            "chrClsCd": info.chr_cls_cd,
        },
    )
    tree = HTMLParser(html)

    return replace(
        annex,
        hwp_url=_build_download_url(_hidden_value(tree, "hanFlSeq")) or annex.hwp_url,
        pdf_url=_build_download_url(_hidden_value(tree, "pdfFlSeq")) or annex.pdf_url,
    )


def _hidden_value(tree: HTMLParser, element_id: str) -> str:
    el = tree.css_first(f"input#{element_id}")
    if el is None:
        return ""
    value = (el.attributes.get("value") or "").strip()
    if not value or value == "0":
        return ""
    return value


def _build_download_url(fl_seq: str) -> str:
    if not fl_seq:
        return ""
    return f"{_ANNEX_DOWNLOAD_URL}?flSeq={fl_seq}"


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    if shutil.which("pdftotext"):
        return _extract_pdf_text_with_pdftotext(pdf_bytes)
    return _extract_pdf_text_with_pypdf(pdf_bytes)


def _extract_pdf_text_with_pdftotext(pdf_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(pdf_bytes)
        tmp.flush()
        result = subprocess.run(
            ["pdftotext", tmp.name, "-"],
            capture_output=True,
            text=True,
            check=True,
        )
    return _normalize_pdf_text(result.stdout)


def _extract_pdf_text_with_pypdf(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return _normalize_pdf_text(text)


def _normalize_pdf_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)
