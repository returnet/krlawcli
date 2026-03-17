# SKILL.md — KLAW: 대한민국 법령 조회 스킬

이 문서만 읽으면 `script/klaw`로 대한민국 법령과 법조문을 검색·조회할 수 있다.

---

## 실행 방법

```bash
script/klaw <명령어> [옵션]
```

처음 실행 시 의존성을 자동 설치한다. **항상 `--json` 플래그를 붙여라.**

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
```

---

## 캐시

`~/.cache/klaw/`에 24시간 TTL로 저장된다. 최신 개정본이 필요하면 `--no-cache`를 사용하라.
