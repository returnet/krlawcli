from typing import Annotated

import typer

from project.cli.display import (
    display_article,
    display_full_text,
    display_json,
    display_law_info,
    display_search_results,
)
from project.core.cache import Cache
from project.core.http_client import HttpClient
from project.law.article import fetch_article
from project.law.parser import fetch_law_info
from project.law.resolver import resolve_lsi_seq
from project.law.search import search_laws

_JsonFlag = Annotated[bool, typer.Option("--json", help="JSON 형식으로 출력")]
_NoCache = Annotated[bool, typer.Option("--no-cache", help="캐시 무시")]


def _make_client(no_cache: bool = False) -> HttpClient:
    cache = None if no_cache else Cache()
    return HttpClient(cache=cache)


def search_command(
    query: Annotated[str, typer.Argument(help="검색어")],
    json_output: _JsonFlag = False,
    no_cache: _NoCache = False,
    max_results: Annotated[int, typer.Option("--max", help="최대 결과 수")] = 20,
) -> None:
    """법령 검색."""
    client = _make_client(no_cache)
    results = search_laws(query, client, max_results=max_results)
    if json_output:
        display_json([r.to_dict() for r in results])
    else:
        display_search_results(results)


def show_command(
    law_name: Annotated[str, typer.Argument(help="법령 이름")],
    json_output: _JsonFlag = False,
    no_cache: _NoCache = False,
) -> None:
    """법령 조회 (조문 목록)."""
    client = _make_client(no_cache)
    lsi_seq = resolve_lsi_seq(law_name, client)
    info = fetch_law_info(lsi_seq, client)
    if json_output:
        display_json(info.to_dict())
    else:
        display_law_info(info)


def article_command(
    law_name: Annotated[str, typer.Argument(help="법령 이름")],
    article_number: Annotated[str, typer.Argument(help="조문 번호 (예: 제1조, 1)")],
    json_output: _JsonFlag = False,
    no_cache: _NoCache = False,
) -> None:
    """특정 조문 조회."""
    client = _make_client(no_cache)
    article = fetch_article(law_name, article_number, client)
    if json_output:
        display_json(article.to_dict())
    else:
        display_article(article)


def text_command(
    law_name: Annotated[str, typer.Argument(help="법령 이름")],
    json_output: _JsonFlag = False,
    no_cache: _NoCache = False,
) -> None:
    """법령 전문 조회."""
    client = _make_client(no_cache)
    lsi_seq = resolve_lsi_seq(law_name, client)
    info = fetch_law_info(lsi_seq, client)
    if json_output:
        display_json(
            {
                "law_name": info.law_name,
                "lsiSeq": info.lsi_seq,
                "full_text": info.full_text,
            }
        )
    else:
        display_full_text(info)
