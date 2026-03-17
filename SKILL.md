---
name: klaw
description: >
  대한민국 법령·조문 조회. 법령명·처벌 조항·의무 요건을 찾아야 할 때 사용하라.
  script/klaw 바이너리로 law.go.kr에서 실시간 조회한다.
---

# SKILL.md — KLAW: 대한민국 법령 조회 스킬

이 문서만 읽으면 `script/klaw`로 대한민국 법령과 법조문을 검색·조회할 수 있다.

---

## 설치 위치

이 스킬은 아래 경로에 디렉토리 통째로 복사하여 사용한다.

| 도구 | 스킬 디렉토리 |
|------|--------------|
| Claude Code | `~/.claude/skills/klaw/` |
| Codex | `~/.codex/skills/klaw/` |
| opencode | `~/.config/opencode/skills/klaw/` |

어느 도구든 추가 설정 없이 디렉토리를 복사하면 바로 작동한다.

---

## 실행 방법

```bash
# 스킬 디렉토리에서 실행 (Codex / opencode)
./script/klaw <명령어> [옵션]

# Claude Code — $CLAUDE_SKILL_DIR 환경변수 사용
$CLAUDE_SKILL_DIR/script/klaw <명령어> [옵션]
```

처음 실행 시 의존성을 자동 설치한다. **항상 `--json` 플래그를 붙여라.**

이 문서의 모든 예시는 `script/klaw`로 표기한다.
- **Claude Code**: `script/klaw` → `$CLAUDE_SKILL_DIR/script/klaw`
- **Codex / opencode**: `script/klaw` → `./script/klaw` (CWD = 스킬 루트)

---

## 필수 규칙 (반드시 지킬 것)

### 규칙 1 — 공백 포함 인수는 반드시 따옴표로 감싼다

```bash
# 틀림 (셸이 두 개의 인수로 분리해 오류 발생)
script/klaw search 청소년 보호법 --json
script/klaw search 청소년 출입금지 -s body --json
script/klaw article 청소년 보호법 제26조 --json

# 올바름
script/klaw search "청소년 보호법" --json
script/klaw search "청소년 출입금지" -s body --json
script/klaw article "청소년 보호법" 제26조 --json
```

**법령명이나 검색 키워드에 띄어쓰기가 있으면 반드시 `"..."` 로 감싼다.**

### 규칙 2 — `article` 전에 `show`로 조문 번호를 확인한다

`article` 명령은 정확한 조문 번호가 없으면 실패한다(종료 코드 3).
반드시 먼저 `show`로 해당 법령의 조문 목록을 확인한 뒤, 목록에 있는 번호를 사용하라.

```bash
# 1단계: 조문 목록 확인
script/klaw show "청소년 보호법" --json

# 2단계: 목록에서 찾은 번호로 전문 조회
script/klaw article "청소년 보호법" 제26조 --json
```

### 규칙 3 — 한 번에 명령 하나씩 실행하고 출력을 확인한다

여러 명령을 동시에 실행하지 마라. 앞 명령의 출력을 확인한 뒤에 다음 명령을 실행하라.

### 규칙 4 — 종료 코드 3이면 `search`로 법령명을 먼저 찾는다

```bash
# "법령 없음" 오류가 나면 → search로 정확한 이름 확인
script/klaw search "소년" --json
# 결과의 law_name 값을 그대로 사용
```

### 규칙 5 — `show` 결과 `articles: []`이면 `--no-cache` 후 재시도

일부 법령은 시행일(efYd)과 공포일이 달라 캐시 오염 시 빈 결과를 반환할 수 있다.

```bash
# 빈 결과 → 캐시 무시 후 재시도
script/klaw show "식품 등의 표시ㆍ광고에 관한 법률" --json --no-cache
```

재시도 후에도 빈 결과면 종료 코드 1(네트워크 오류) 메시지를 확인하라.

---

## 명령어 참조

### 1. `search` — 법령·조문 검색

```bash
script/klaw search <키워드> [--section <name|body|title>] [--page N] [--max N] --json
```

| `--section` 값 | 검색 대상 | 사용 시점 |
|--------------|----------|---------|
| `name` (기본) | 법령명 | 법령 이름을 알 때 |
| `body` | 조문 본문 | 특정 개념·행위가 언급된 조문 찾기 |
| `title` | 조문 제목 | 특정 주제의 조문 제목 찾기 |

`--page N`: 페이지 번호 (기본 1). `has_next: true`이면 다음 페이지 있음.
`--max N`: 페이지당 최대 결과 수 (기본 20, 최대 100).

#### 출력 — `--section name` (법령명 검색)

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

#### 출력 — `--section body` 또는 `--section title` (조문 검색)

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

---

### 2. `show` — 법령 전체 조문 목록 조회

```bash
script/klaw show <법령명> --json
```

법령의 모든 조문 번호와 제목을 반환한다.
`article` 명령 전에 항상 이 명령으로 조문 번호를 확인하라.

```bash
script/klaw show 형법 --json
script/klaw show "청소년 보호법" --json   # 법령명에 공백 있으면 따옴표
```

출력:
```json
{
  "law_name": "형법",
  "lsiSeq": "284025",
  "articles": [
    {"article": "제1조", "title": "범죄의 성립과 처벌", "text": "..."},
    {"article": "제2조", "title": "국내범", "text": "..."}
  ]
}
```

---

### 3. `article` — 특정 조문 전문 조회

```bash
script/klaw article <법령명> <조문번호> --json
```

`조문번호`는 "제250조", "250", "250조" 모두 허용된다.
**반드시 `show`로 번호를 확인한 뒤 사용하라.**

```bash
script/klaw article 형법 제250조 --json
script/klaw article "근로기준법" 제23조 --json
```

출력:
```json
{"article": "제250조", "title": "살인, 존속살해", "text": "사람을 살해한 자는 사형, 무기 또는 5년 이상의 징역에 처한다. ..."}
```

---

### 4. `text` — 법령 전문(全文) 조회

```bash
script/klaw text <법령명> --json
```

`show`와 동일한 법령을 서식 없는 전문 텍스트로 반환한다.

---

## 공통 옵션

| 옵션 | 설명 |
|------|------|
| `--json` | JSON 출력 (필수) |
| `--no-cache` | 캐시 무시, 최신 데이터 강제 조회 |
| `--max N` | `search` 결과 최대 수 (기본 20) |

---

## 표준 워크플로우

### 법령 이름을 알고 있을 때

```bash
# 1. 조문 목록 확인
script/klaw show 형법 --json

# 2. 원하는 조문 전문 조회 (목록에서 확인한 번호 사용)
script/klaw article 형법 제250조 --json
```

### 특정 개념·행위가 어느 조문에 있는지 모를 때

```bash
# 1. 조문 본문 검색 (단일 키워드 또는 따옴표로 감싼 구문)
script/klaw search "야간작업" -s body --json

# 2. 결과의 law_name과 article_number 확인
# 3. 해당 법령의 조문 목록 확인
script/klaw show "근로기준법" --json

# 4. 조문 전문 조회
script/klaw article "근로기준법" 제56조 --json
```

### 법령명을 모를 때

```bash
# 1. 이름으로 검색해 정확한 law_name 확보
script/klaw search "청소년" --json

# 2. 결과의 law_name 값을 그대로 사용 (절대 추측하지 말 것)
script/klaw show "청소년 보호법" --json
```

### 결과가 많아 여러 페이지에 걸칠 때

```bash
script/klaw search "계약" -s body --page 1 --json   # has_next 확인
script/klaw search "계약" -s body --page 2 --json
```

데이터 수집이 끝나면 반드시 아래 "리포트 출력 양식" 중 하나로 정리하여 출력하라.

---

## 리포트 출력 양식

이 스킬의 최종 목적은 klaw로 수집한 데이터를 **양식 갖춘 리포트**로 사용자에게 전달하는 것이다.
데이터 수집 후 반드시 아래 양식 중 하나로 정리하여 출력하라.

### 유형 A: 법령·조문 조회 리포트

법령/조문을 찾아달라는 요청에 사용한다.

**양식:**
- 법령 정식 명칭
- 소관 부처 / 법령 유형 (법률, 시행령, 시행규칙 등)
- 조문 번호 및 제목
- 조문 전문 인용 (`>` 블록인용)
- 관련 조문이 있으면 함께 안내

**예시:**

```
## 근로기준법 제56조 (연장·야간 및 휴일 근로)

- **법령**: 근로기준법
- **법령 유형**: 법률
- **조문**: 제56조 (연장·야간 및 휴일 근로)

> ① 사용자는 연장근로에 대하여는 통상임금의 100분의 50 이상을 가산하여 근로자에게 지급하여야 한다.
> ...

**관련 조문**: 제53조(연장 근로의 제한), 제57조(보상 휴가제)
```

---

### 유형 B: 사례·질의 분석 리포트

법적 질문, 사례 기반 질의에 사용한다.

**양식:**
- `## 질의 요약` (한 문장)
- `### 관련 법령 및 조문` (근거 법령 나열)
- `### 분석` (조문 인용 + 해석, 시나리오별 정리 표 포함)
- `### 결론` (핵심 답변 요약)
- 면책 문구

**예시 구조:**

```
## [질의 제목]

### 관련 법령 및 조문
- 청소년 보호법 제29조 (청소년 출입·고용금지)
- 청소년 보호법 제50조 (과태료·통보)

### 분석

#### 1. [조문명] — [핵심 요지]
> 조문 전문 인용

해석: ...

#### 2. [조문명] — [핵심 요지]
> 조문 전문 인용

해석: ...

| 시나리오 | 결과 A | 결과 B |
|----------|--------|--------|
| ...      | ...    | ...    |

### 결론
핵심 답변 요약.

---
(면책 문구)
```

---

### 유형 C: 일반 법률 정보 리포트

비교, 요약, 개관 등 일반 법률 정보 제공에 사용한다.

**양식:**
- `## 주제`
- `### 관련 법령 목록` (정식명칭 + 조문 범위)
- `### 내용 정리` (표, 목록 활용)
- 면책 문구

---

### 면책 문구 (모든 리포트 말미에 필수)

> **면책 안내**: 이 정보는 법률 데이터베이스(law.go.kr)에서 조회한 법령 원문을 바탕으로
> AI가 정리한 것으로, 전문적인 법률 자문이 아닙니다. 구체적 사안에 대해서는 반드시
> 변호사 등 법률 전문가의 조언을 구하시기 바랍니다.

---

## 종료 코드

| 코드 | 의미 | 대처 |
|------|------|------|
| 0 | 성공 | — |
| 1 | 네트워크 오류 | 재시도 |
| 2 | 파싱 오류 | `--no-cache` 후 재시도 |
| 3 | 법령 없음 | `search`로 정확한 법령명 확인 후 재시도 |
| 4 | 잘못된 인수 | 공백 포함 인수에 따옴표 추가 |

---

## 자주 하는 실수 (하지 말 것)

```bash
# 잘못 — 공백 있는 키워드에 따옴표 없음
script/klaw search 청소년 보호법 --json          # 오류
script/klaw article 청소년 보호법 제26조 --json  # 오류

# 잘못 — show 없이 article 바로 시도
script/klaw article 소년법 제4조 --json   # 조문 번호가 실제로 없으면 실패

# 잘못 — 법령명 추측
script/klaw show 미성년자보호법 --json    # 실제 법령명이 다를 수 있음

# 잘못 — article 결과만 믿고 각 호 내용이 완전하다고 가정
# "다음 각 호의 어느 하나에 해당하는 자는..." 이후 내용이
# 필요하면 text 명령으로 전문을 보완하라
script/klaw text "사료관리법" --json      # 전문에는 각 호 상세 내용 포함
```

---

## 캐시

`~/.cache/klaw/`에 24시간 TTL로 저장된다. 최신 개정본이 필요하면 `--no-cache`를 사용하라.
