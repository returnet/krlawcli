import re

from project.core.exceptions import LawNotFoundError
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

    raise LawNotFoundError(
        f"{law_name}에서 {article_number}를 찾을 수 없습니다."
    )


def _normalize_article_number(number: str) -> str:
    """'제1조', '1조', '1' 등을 '제1조' 형식으로 정규화."""
    number = number.strip()
    if re.match(r"^제\d+조", number):
        return number
    match = re.match(r"^(\d+)조?", number)
    if match:
        return f"제{match.group(1)}조"
    return number
