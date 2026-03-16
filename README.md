# klaw-skill
> 대한민국 법령 조회 Agent Skill + CLI (API 없이 law.go.kr 스크래핑)

## Overview

klaw는 국가법령정보센터(law.go.kr)를 웹 스크래핑으로 조회하는 CLI 도구 겸 LLM 에이전트 스킬이다.
API 키 없이 동작하며, JSON 출력으로 에이전트 통합을 지원한다.

## Tech Stack

- Python 3.12
- [uv](https://docs.astral.sh/uv/) (패키지 관리)
- requests + selectolax (HTTP / HTML 파싱)
- typer + rich (CLI / 출력)

## Getting Started

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

### Installation

```bash
uv sync
```

### Running

```bash
# CLI 직접 실행
uv run klaw --help

# 또는 script/klaw (에이전트 진입점)
script/klaw --help
```

### Testing

```bash
make test        # 단위 테스트
make test-live   # 라이브 통합 테스트 (네트워크 필요)
make lint        # 린트
```

## Project Structure

```
project/
  core/         - HTTP 클라이언트, 캐시
  law/          - 검색, 파싱, 조문 추출
  cli/          - Typer CLI, 출력 포맷
script/
  klaw          - 에이전트/사용자 진입점
tests/          - 단위 테스트 (fixture 기반)
SKILL.md        - 에이전트 사용 가이드
```

## Commands

| 명령어 | 설명 |
|--------|------|
| `klaw search <query>` | 법령 검색 |
| `klaw show <법령명>` | 법령 조문 목록 |
| `klaw article <법령명> <조문번호>` | 특정 조문 조회 |
| `klaw text <법령명>` | 법령 전문 |

모든 명령에 `--json` 플래그로 JSON 출력 가능.

## Development Workflow

```bash
make check   # lint + test
make fmt     # 포맷
```

## License

MIT
