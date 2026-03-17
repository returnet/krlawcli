"""
통합 테스트 (live 네트워크 필요).
기본적으로 건너뜀: pytest -m live 로 실행.
"""
import pytest

from project.core.http_client import HttpClient
from project.law.parser import fetch_law_info
from project.law.resolver import resolve_lsi_seq
from project.law.search import search_laws


@pytest.mark.live
def test_search_laws_live():
    client = HttpClient()
    response = search_laws("형법", client, max_results=5)
    assert len(response.results) > 0
    assert any("형법" in r.law_name for r in response.results)


@pytest.mark.live
def test_resolve_lsi_seq_live():
    client = HttpClient()
    lsi_seq = resolve_lsi_seq("형법", client)
    assert lsi_seq.isdigit()


@pytest.mark.live
def test_fetch_law_info_live():
    client = HttpClient()
    lsi_seq = resolve_lsi_seq("형법", client)
    info = fetch_law_info(lsi_seq, client)
    assert info.law_name
    assert info.lsi_seq == lsi_seq
