from project.core.exceptions import LawNotFoundError
from project.core.http_client import HttpClient
from project.law.search import search_laws


def resolve_lsi_seq(law_name: str, client: HttpClient) -> str:
    """법령 이름으로 lsiSeq를 반환. 정확한 이름 매칭 우선, 없으면 첫 번째 결과 사용."""
    response = search_laws(law_name, client, max_results=20)
    results = response.results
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
