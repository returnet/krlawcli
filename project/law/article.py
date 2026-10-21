import re

from project.core.exceptions import InvalidArgsError, LawNotFoundError
from project.core.http_client import HttpClient
from project.law.models import Article
from project.law.parser import fetch_law_info
from project.law.resolver import resolve_lsi_seq


def fetch_article(law_name: str, article_number: str, client: HttpClient) -> Article:
    """특정 법령의 특정 조문을 조회."""
    normalized = _normalize_article_number(article_number)
    lsi_seq = resolve_lsi_seq(law_name, client)
    law_info = fetch_law_info(lsi_seq, client)

    for article in law_info.articles:
        if _normalize_article_number(article.number) == normalized:
            return article

    raise LawNotFoundError(f"{law_name}에서 {article_number}를 찾을 수 없습니다.")


def _normalize_article_number(number: str) -> str:
    """조문 전체를 검증하고 가지번호를 보존해 정규화."""
    match = re.fullmatch(
        r"제?([1-9][0-9]*)조?(?:의([1-9][0-9]*))?", re.sub(r"\s+", "", number)
    )
    if not match:
        raise InvalidArgsError(f"잘못된 조문 번호: {number!r} (예: 제2조, 2조의2)")
    main, branch = match.groups()
    return f"제{main}조" + (f"의{branch}" if branch else "")
