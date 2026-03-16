# SKILL.md — KLAW Agent Skill

## 개요

KLAW는 대한민국 법령을 조회하는 Agent Skill이다.
law.go.kr를 웹 스크래핑으로 조회하며, JSON 출력을 통해 LLM 에이전트와 통합된다.

## 실행 방법

```bash
script/klaw <command> [options]
```

처음 실행 시 자동으로 `uv sync`를 수행하여 의존성을 설치한다.

## 명령어

### search — 법령 검색

```bash
script/klaw search <query> [--json] [--max N]
```

예시:
```bash
script/klaw search 형법 --json
script/klaw search 근로기준법
```

JSON 출력:
```json
[
  {"law_name": "형법", "lsi_seq": "61603", "law_type": "법률"},
  ...
]
```

### show — 법령 전체 조문 조회

```bash
script/klaw show <law_name> [--json]
```

예시:
```bash
script/klaw show 형법 --json
```

JSON 출력:
```json
{
  "law_name": "형법",
  "lsiSeq": "61603",
  "articles": [
    {"article": "제1조", "title": "범죄의 성립과 처벌", "text": "..."},
    ...
  ]
}
```

### article — 특정 조문 조회

```bash
script/klaw article <law_name> <article_number> [--json]
```

예시:
```bash
script/klaw article 형법 제297조 --json
script/klaw article 근로기준법 36 --json
```

JSON 출력:
```json
{"article": "제297조", "title": "강간", "text": "..."}
```

### text — 법령 전문 조회

```bash
script/klaw text <law_name> [--json]
```

## Agent 사용 가이드

LLM 에이전트가 법령을 조회할 때:

1. **법령 검색**: `script/klaw search <키워드> --json`
2. **조문 조회**: `script/klaw article <법령명> <조문번호> --json`
3. **전체 조회**: `script/klaw show <법령명> --json`

## 옵션

| 옵션 | 설명 |
|------|------|
| `--json` | JSON 형식으로 출력 |
| `--no-cache` | 캐시 무시, 항상 새로 조회 |
| `--max N` | 검색 결과 최대 수 (search 전용) |

## 종료 코드

| 코드 | 의미 |
|------|------|
| 0 | 성공 |
| 1 | 네트워크 오류 |
| 2 | 파싱 오류 |
| 3 | 법령 없음 |
| 4 | 잘못된 인수 |

## 캐시

`~/.cache/klaw/`에 24시간 TTL로 캐시된다.
