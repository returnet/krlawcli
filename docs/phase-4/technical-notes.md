# Phase 4 기술 노트

## script/klaw 설계

shell wrapper 방식:
- `.venv` 없으면 `uv sync --quiet` 자동 실행
- `uv run --project` 로 올바른 프로젝트 컨텍스트 보장
- `exec`으로 프로세스 교체 (불필요한 shell 프로세스 없음)

## SKILL.md

에이전트 사용 가이드:
- 모든 명령 예시 포함
- JSON 출력 포맷 명시
- 종료 코드 문서화

## Makefile 타겟

| 타겟 | 설명 |
|------|------|
| `make install` | uv sync |
| `make test` | 단위 테스트 (live 제외) |
| `make test-live` | 라이브 테스트 |
| `make lint` | ruff check |
| `make fmt` | ruff format |
| `make check` | lint + test |
