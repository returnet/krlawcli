# SKILL.md — KLAW: 대한민국 법령 조회 스킬

이 문서만 읽으면 LLM이 `script/klaw`를 사용하여 대한민국 법령과 법조문을 검색·조회할 수 있다.

---

## 실행 방법

```bash
script/klaw <command> [options]
```

처음 실행 시 `uv sync`로 의존성을 자동 설치한다. 이후 호출은 즉시 실행된다.

**항상 `--json` 플래그를 붙여 사용하라.** 파싱 가능한 구조화된 출력을 보장한다.

---

## 명령어 참조

### 1. `search` — 법령·조문 검색

```
script/klaw search <키워드> [--section <name|body|title>] [--page N] [--max N] [--json]
```

| `--section` 값 | 검색 대상 | 용도 |
|--------------|----------|------|
| `name` (기본) | 법령명 | 법령 이름을 알 때 |
| `body` | 조문 본문 | 특정 개념·행위가 언급된 조문 찾기 |
| `title` | 조문 제목 | 특정 주제의 조문 제목 찾기 |

**`--page N`**: 페이지 번호 (기본 1). `has_next: true`이면 다음 페이지 존재.
**`--max N`**: 페이지당 최대 결과 수 (기본 20, 최대 100).

#### 출력 형식 — `--section name` (법령명 검색)

```json
{
  "results": [
    {"law_name": "형법", "lsi_seq": "284025", "law_type": "법령"},
    {"law_name": "군형법", "lsi_seq": "235555", "law_type": "법령"}
  ],
  "total_count": 9,
  "page": 1,
  "has_next": false
}
```

#### 출력 형식 — `--section body` 또는 `--section title` (조문 검색)

```json
{
  "results": [
    {
      "law_name": "형법",
      "lsi_seq": "284025",
      "law_type": "법령",
      "matched_articles": [
        {"article_number": "제250조", "article_title": "살인, 존속살해"},
        {"article_number": "제252조", "article_title": "촉탁, 승낙에 의한 살인등"}
      ]
    }
  ],
  "total_count": 101,
  "page": 1,
  "has_next": true
}
```

---

### 2. `article` — 특정 조문 전문 조회

```
script/klaw article <법령명> <조문번호> [--json]
```

`article_number`는 "제250조", "250", "250조" 모두 허용된다.

```bash
script/klaw article 형법 제250조 --json
script/klaw article 근로기준법 36 --json
```

출력:
```json
{"article": "제250조", "title": "살인, 존속살해", "text": "사람을 살해한 자는 사형, 무기 또는 5년 이상의 징역에 처한다. ..."}
```

---

### 3. `show` — 법령 전체 조문 목록 조회

```
script/klaw show <법령명> [--json]
```

```bash
script/klaw show 형법 --json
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

### 4. `text` — 법령 전문(全文) 조회

```
script/klaw text <법령명> [--json]
```

`show`와 동일한 법령을 조회하되, 서식 없는 전문 텍스트로 반환한다.

---

## 공통 옵션

| 옵션 | 설명 |
|------|------|
| `--json` | JSON 출력 (LLM 사용 시 필수) |
| `--no-cache` | 캐시 무시, 최신 데이터 강제 조회 |
| `--max N` | `search` 결과 최대 수 (기본 20) |

---

## 검색 워크플로우

### 패턴 A: 법령명으로 시작해 조문으로 드릴다운

```
법령명을 알 때 → search(name) → article
```

```bash
# 1. 형법 lsi_seq 확인
script/klaw search 형법 --json

# 2. 원하는 조문 전문 조회
script/klaw article 형법 제250조 --json
```

---

### 패턴 B: 개념·행위 키워드로 관련 조문 찾기 (핵심 시멘틱 검색)

```
특정 개념이 어느 법의 어느 조문에 규정되었는지 모를 때 → search(body)
```

```bash
# "개인정보"가 본문에 등장하는 조문 찾기
script/klaw search 개인정보 -s body --json

# 결과에서 law_name + article_number 확인 후 전문 조회
script/klaw article 개인정보 보호법 제17조 --json
```

---

### 패턴 C: 조문 제목으로 탐색

```
특정 주제의 조문 제목이 있는 법 찾기 → search(title)
```

```bash
script/klaw search 손해배상 -s title --json
```

---

### 패턴 D: 페이지네이션으로 전체 결과 수집

`has_next: true`이면 `--page` 값을 올려 계속 조회한다.

```bash
script/klaw search 계약 -s body --page 1 --json   # total_count, has_next 확인
script/klaw search 계약 -s body --page 2 --json
script/klaw search 계약 -s body --page 3 --json
```

---

## 종료 코드

| 코드 | 의미 |
|------|------|
| 0 | 성공 |
| 1 | 네트워크 오류 |
| 2 | 파싱 오류 |
| 3 | 법령 없음 |
| 4 | 잘못된 인수 |

---

## 캐시

`~/.cache/klaw/`에 24시간 TTL로 저장된다. 법령이 최근 개정되었거나 최신성이 중요하면 `--no-cache`를 사용하라.

---

## 빠른 참조 예시

```bash
# 법령명 검색
script/klaw search 근로기준법 --json

# 조문 본문에서 키워드 검색
script/klaw search 야간작업 -s body --json

# 조문 제목에서 키워드 검색
script/klaw search 해고 -s title --json

# 다음 페이지
script/klaw search 해고 -s body --page 2 --json

# 조문 전문
script/klaw article 근로기준법 제23조 --json

# 법령 전체 조문 목록
script/klaw show 근로기준법 --json
```
