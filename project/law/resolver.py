from project.core.exceptions import LawNotFoundError
from project.core.http_client import HttpClient
from project.law.search import search_laws


def resolve_lsi_seq(law_name: str, client: HttpClient) -> str:
    """법령 이름으로 lsiSeq를 반환. 정확한 이름과 현행 법령을 우선한다."""
    response = search_laws(law_name, client, max_results=20)
    # 안정 정렬: 검색 순서를 유지하면서 시행 예정 법령을 뒤로 보낸다.
    results = sorted(response.results, key=lambda r: not r.is_current)
    if not results:
        raise LawNotFoundError(f"법령을 찾을 수 없습니다: {law_name}")

    # 정확한 이름 매칭 우선
    for result in results:
        if result.law_name == law_name:
            return result.lsi_seq

    # 포함 매칭
    for result in results:
        if law_name in result.law_name:
            return result.lsi_seq

    # 첫 번째 결과 반환
    return results[0].lsi_seq
