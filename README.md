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

### 설치 프롬프트

복사만 해 둔 뒤 에이전트가 직접 찾아 등록하게 하려면 아래 프롬프트를 그대로 사용하면 된다.

(설치 테스트는 Codex 에서만 실시되었음)

**Claude Code**

```text
내 Mac에서 `krlawcli` 스킬 폴더를 찾아 Claude Code 스킬로 등록해줘.

조건:
- 소스는 `SKILL.md`가 있고 `script/klaw`와 `project/`가 함께 있는 `krlawcli` 폴더여야 해.
- 먼저 다음 후보 경로를 찾아봐:
  - ~/.claude/skills
  - ~/.codex/skills
  - ~/.agents/skills
  - ~/.config/opencode/skills
  - ~/Documents
  - ~/Desktop
  - ~/Library/Mobile Documents/com~apple~CloudDocs/Desktop
- 이미 `krlawcli`가 복사되어 있으면 그 폴더를 소스로 사용해.
- 설치 대상은 `~/.claude/skills/krlawcli`로 해.
- 가능하면 심볼릭 링크를 쓰고, 곤란하면 복사해.
- 이미 설치돼 있으면 중복 생성하지 말고 상태만 점검해.
- 끝나면 실제 소스 경로, 설치 경로, 수행한 명령, 확인 결과를 짧게 보고해.
```

**Codex**

```text
내 Mac에서 `krlawcli` 스킬 폴더를 찾아 Codex 스킬로 등록해줘.

조건:
- 소스는 `SKILL.md`가 있고 `script/klaw`와 `project/`가 함께 있는 `krlawcli` 폴더여야 해.
- 먼저 다음 후보 경로를 찾아봐:
  - ~/.codex/skills
  - ~/.agents/skills
  - ~/.claude/skills
  - ~/.config/opencode/skills
  - ~/Documents
  - ~/Desktop
  - ~/Library/Mobile Documents/com~apple~CloudDocs/Desktop
- 이미 `krlawcli`가 복사되어 있으면 그 폴더를 소스로 사용해.
- 설치 대상은 우선 `~/.codex/skills/krlawcli`로 하고, `~/.agents/skills`가 이미 있으면 그 경로도 함께 점검해.
- 가능하면 심볼릭 링크를 쓰고, 곤란하면 복사해.
- 이미 설치돼 있으면 중복 생성하지 말고 상태만 점검해.
- 끝나면 실제 소스 경로, 설치 경로, 수행한 명령, 확인 결과를 짧게 보고해.
```

**opencode**

```text
내 Mac에서 `krlawcli` 스킬 폴더를 찾아 opencode에서 인식되도록 등록해줘.

조건:
- 소스는 `SKILL.md`가 있고 `script/klaw`와 `project/`가 함께 있는 `krlawcli` 폴더여야 해.
- 먼저 다음 후보 경로를 찾아봐:
  - ~/.config/opencode/skills
  - ~/.claude/skills
  - ~/.codex/skills
  - ~/.agents/skills
  - ~/Documents
  - ~/Desktop
  - ~/Library/Mobile Documents/com~apple~CloudDocs/Desktop
- 이미 `krlawcli`가 복사되어 있으면 그 폴더를 소스로 사용해.
- 설치 대상은 `~/.config/opencode/skills/krlawcli`로 해.
- 가능하면 심볼릭 링크를 쓰고, 곤란하면 복사해.
- 그리고 `~/.config/opencode/opencode.json`의 `skills.paths`에 `~/.config/opencode/skills`가 없으면 추가해.
- 기존 opencode 설정은 보존하고, 필요한 값만 최소 수정해.
- 끝나면 실제 소스 경로, 설치 경로, 수정한 설정 키, 확인 결과를 짧게 보고해.
```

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

## 문서

| 문서 | 내용 |
|------|------|
| [`SKILL.md`](SKILL.md) | LLM 에이전트 사용 가이드 |
| [`project/docs/failure-case-study.md`](project/docs/failure-case-study.md) | 개발 과정 실패 사례 강의 |
| [`project/docs/technical-deep-dive.md`](project/docs/technical-deep-dive.md) | 핵심 기술 및 아키텍처 강의 |

## 라이선스
- 기능 (SKILL.md, project/, script/ 등)
GPLv2

- 개발/기술 문서 (failure-case-study.md, technical-deep-dive.md)
 MIT
