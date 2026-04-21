# krlawcli

> 대한민국 법령 조회 CLI + LLM 에이전트 스킬 (API 없이 law.go.kr 스크래핑)

## 개요

`krlawcli`는 국가법령정보센터(law.go.kr)를 스크래핑하여 법령과 조문을 조회하는 도구다.
API 키 없이 동작하며, `--json` 출력으로 LLM 에이전트와 통합된다.

## 요구사항

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (`script/klaw` 최초 실행 시 의존성 자동 설치)

## 실행

```bash
script/klaw --help
```

`script/klaw`를 실행하면 `uv sync`를 자동으로 처리한다. 별도 설치 단계 없음.

## LLM 에이전트 스킬로 사용

[`SKILL.md`](SKILL.md)를 참조하라. 에이전트가 해당 파일만 읽으면 법령 시멘틱 검색 워크플로우를 수행할 수 있다.

스킬 디렉토리에 이 저장소를 통째로 복사하면 바로 작동한다.

| 도구 | 경로 |
|------|------|
| Claude Code | `~/.claude/skills/krlawcli/` |
| Codex | `~/.codex/skills/krlawcli/` |
| opencode | `~/.config/opencode/skills/krlawcli/` |

## 명령어

### search — 법령·조문 검색

```bash
# 법령명으로 검색 (기본)
script/klaw search 형법 --json

# 조문 본문에서 키워드 검색
script/klaw search "개인정보" -s body --json

# 조문 제목으로 검색
script/klaw search "손해배상" -s title --json

# 페이지네이션 (has_next: true 이면 다음 페이지 존재)
script/klaw search "계약" -s body --page 2 --json
```

**출력 (법령명 검색)**
```json
{
  "results": [
    {"law_name": "형법", "lsi_seq": "284025", "law_type": "법령"}
  ],
  "total_count": 9,
  "page": 1,
  "has_next": false
}
```

**출력 (조문 검색)**
```json
{
  "results": [
    {
      "law_name": "형법",
      "lsi_seq": "284025",
      "law_type": "법령",
      "matched_articles": [
        {"article_number": "제250조", "article_title": "살인, 존속살해"}
      ]
    }
  ],
  "total_count": 101,
  "page": 1,
  "has_next": true
}
```

### show — 법령 전체 조문 목록

```bash
script/klaw show 형법 --json
script/klaw show "근로기준법" --json
```

### article — 특정 조문 전문 조회

```bash
script/klaw article 형법 제250조 --json
script/klaw article "근로기준법" 제23조 --json
```

```json
{"article": "제250조", "title": "살인, 존속살해", "text": "사람을 살해한 자는..."}
```

### annex — 법령 별표 조회

```bash
# 별표 목록
script/klaw annex "근로기준법" --json

# 특정 별표 본문
script/klaw annex "근로기준법" "신체장해등급" --json
script/klaw annex "근로기준법" "별표 1" --json
```

### text — 법령 전문(全文)

```bash
script/klaw text 형법 --json
```

## 옵션

| 옵션 | 설명 |
|------|------|
| `--json` | JSON 출력 |
| `--no-cache` | 캐시 무시 (최신 데이터 강제 조회) |
| `--max N` | 검색 결과 최대 수 (기본 20, 최대 100) |
| `--section / -s` | 검색 범위: `name`(법령명) \| `body`(조문내용) \| `title`(조문제목) |
| `--page / -p` | 페이지 번호 (기본 1) |

## 프로젝트 구조

```
project/
  core/       HTTP 클라이언트, 파일 캐시
  law/        검색, 파서, 조문 추출, 모델
  cli/        Typer 명령어, Rich 출력
  tests/      단위·통합·E2E 테스트
    fixtures/ HTML 픽스처 (오프라인 단위 테스트)
  docs/       기술 문서 및 실패 사례 연구
script/
  klaw        진입점 (uv sync 자동 처리)
SKILL.md      에이전트용 사용 가이드
```

## 개발

```bash
cd project

make test        # 단위 테스트
make test-live   # 통합 테스트 (네트워크 필요)
make lint        # ruff 린트
make check       # lint + test
make fmt         # 포맷
```

## 문서

| 문서 | 내용 |
|------|------|
| [`SKILL.md`](SKILL.md) | LLM 에이전트 사용 가이드 |
| [`project/docs/failure-case-study.md`](project/docs/failure-case-study.md) | 개발 과정 실패 사례 강의 |
| [`project/docs/technical-deep-dive.md`](project/docs/technical-deep-dive.md) | 핵심 기술 및 아키텍처 강의 |

## 라이선스

MIT
