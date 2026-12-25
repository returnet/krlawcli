# 기술 심화 강의 — klaw 내부 구조와 설계 결정

> 이 문서는 klaw에 적용된 알고리즘, 자료구조, 아키텍처 패턴을 설명한다.
> Python, uv, requests, selectolax, typer, rich 같은 기본 기술 스택은 제외하고,
> "왜 이렇게 설계했는가"에 집중한다.

---

## 1. 서버 렌더링 검색과 두 단계 본문 조회

### 검색: 요청 한 번

2026년 사이트 개편 뒤 검색 페이지(`lsSc.do`)는 결과 표를 HTML에 직접 포함한다.
쿠키를 미리 준비하거나 AJAX 요청을 재현할 필요가 없다.

```python
html = client.get(
    "https://www.law.go.kr/LSW/lsSc.do",
    params={"menuId": "1", "subMenuId": "15", "tabMenuId": "81",
            "tabMenuIdx": "1", "query": query, "outmax": "20", "pg": "1"},
    use_cache=False,
)
```

개편 전에는 `JSESSIONID`와 JavaScript가 만드는 `PCID` 쿠키를 재현한 뒤 `lsScListR.do`에
POST했다. 이 과정은 [실패 사례 2](failure-case-study.md)에 기록으로 남아 있다.

### 본문: 요청 두 번

```
1. GET  lsInfoP.do  → 메타 페이지. hidden input에 lsId, 공포일, 시행일 등이 있다.
2. POST lsInfoR.do  → 조문·별표 목록이 있는 본문 HTML
```

### 설계 포인트

`HttpClient`는 `requests.Session`을 감싼다. 연결과 서버가 발급한 쿠키가 두 요청 사이에
유지되고, 재시도와 오류 변환을 한곳에서 처리한다.

---

## 2. 콘텐츠 기반 캐시 키 (Content-Addressed Cache Key)

### 개념

캐시 키를 만드는 방법은 여러 가지다. URL만 쓰거나, URL + params를 문자열로 이어붙이거나.
klaw는 **SHA-256 해시**를 캐시 키로 사용한다.

### 구현

```python
def make_key(self, url: str, params: dict | None = None) -> str:
    raw = url
    if params:
        # 파라미터 순서가 달라도 같은 키가 나오도록 정렬
        raw += "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return hashlib.sha256(raw.encode()).hexdigest()
```

### 왜 SHA-256인가?

| 방법 | 문제점 |
|------|--------|
| URL 문자열 그대로 | 파일시스템에서 `/`, `?`, `&`, 한글이 문제를 일으킴 |
| URL 인코딩 | 파일명이 매우 길어질 수 있음 (URL이 255자 넘으면 파일명 제한 초과) |
| SHA-256 | 항상 64자 hex 문자열, 충돌 확률 사실상 0, 파일시스템 안전 |

`sorted(params.items())`가 중요하다. `{"a": 1, "b": 2}`와 `{"b": 2, "a": 1}`은
동일한 요청이므로 같은 캐시 키를 가져야 한다. Python dict는 삽입 순서를 보장하므로,
정렬 없이는 다른 키가 생성될 수 있다.

### 파일 구조

캐시는 파일 2개 쌍으로 저장된다.

```
~/.cache/klaw/
  abc123...def  ← HTML 본문 (UTF-8)
  abc123...def.meta  ← {"timestamp": 1710000000.0}
```

TTL 확인은 `.meta` 파일의 timestamp와 현재 시간을 비교한다. 만료된 파일은 즉시 삭제한다.

---

## 3. 지수 백오프 재시도 (Exponential Backoff Retry)

### 개념

네트워크 요청이 실패했을 때 즉시 재시도하면 서버에 부하를 가중시키고, 잠깐의 네트워크 불안정에도
전체 실패로 이어진다. 지수 백오프는 재시도 간격을 점점 늘려 서버에 여유를 준다.

### klaw의 두 레이어

**레이어 1: urllib3 Retry (HTTP 에러 코드 기반)**

```python
retry = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
)
```

- `backoff_factor=1`: 재시도 간격 = `{backoff_factor} * (2 ** (retry_number - 1))` → 1초, 2초, 4초
- `status_forcelist`: 서버 과부하(429), 서버 오류(5xx)에만 재시도. 404는 재시도 안 함.

**레이어 2: 수동 retry (연결 실패 기반)**

```python
_RETRY_DELAYS = [1, 2, 4]

for attempt, delay in enumerate([0] + _RETRY_DELAYS):
    if delay:
        time.sleep(delay)
    try:
        response = self._session.get(url, ...)
        return response.text
    except requests.exceptions.ConnectionError as e:
        if attempt == len(_RETRY_DELAYS):
            raise NetworkError(...) from e
```

첫 시도는 delay=0 (즉시), 실패하면 1초, 2초, 4초 대기 후 재시도.
`[0] + _RETRY_DELAYS`는 "첫 시도 포함 총 4번 시도" 패턴을 깔끔하게 표현한다.

---

## 4. CSS 셀렉터 폴백 체인 (Selector Fallback Chain)

### 문제

law.go.kr는 법령 조회 URL이 `lsInfoP.do`로 고정되어 있지만, 법령 유형에 따라 내부 HTML 구조가 다를 수 있다. 단일 셀렉터로는 모든 경우를 커버할 수 없다.

### 패턴

```python
def _extract_law_name(tree: HTMLParser) -> str:
    # 1순위: 실제 DOM 구조에서 확인된 셀렉터
    el = tree.css_first("#conTop h2")
    if el:
        return el.text(strip=True)

    # 2순위, 3순위: 폴백
    for sel in ["h1.law_title", ".law_nm", "title"]:
        el = tree.css_first(sel)
        if el:
            text = el.text(strip=True)
            if sel == "title":
                # <title> 태그는 " - 국가법령정보센터" 같은 suffix 제거 필요
                text = re.sub(r"\s*[-|]\s*국가법령정보센터.*$", "", text).strip()
            if text:
                return text
    return ""
```

이 패턴의 특징:
- 가장 구체적인(reliable) 셀렉터를 먼저 시도
- 실패하면 점점 일반적인 셀렉터로 후퇴
- 각 단계에서 빈 문자열 여부를 검사해 false positive 방지

selectolax의 `css_first()`는 매칭이 없으면 `None`을 반환하므로, `if el:` 체크로 폴백 흐름을 제어한다.

---

## 5. Enum 기반 전략 패턴 (Enum-Driven Strategy)

### 개념

전략 패턴(Strategy Pattern)은 알고리즘을 인터페이스로 추상화해 런타임에 교체 가능하게 한다.
klaw는 클래스 계층 없이 **Enum + 매핑·조건 분기**로 가벼운 전략 패턴을 구현한다.

### 구조

```python
class SearchSection(str, Enum):
    LAW_NAME = "lawNm"
    ARTICLE_BODY = "joBody"
    ARTICLE_TITLE = "joTtl"
```

`SearchSection`은 세 가지 차원에서 분기를 제어한다.

**차원 1: 검색 탭**
```python
_SECTION_TABS = {  # (tabMenuIdx, tabMenuId)
    SearchSection.LAW_NAME: ("1", "81"),
    SearchSection.ARTICLE_BODY: ("3", "85"),
    SearchSection.ARTICLE_TITLE: ("4", "87"),
}
```

실제 검색 범위를 정하는 값은 `tabMenuIdx`다. `tabMenuId`나 `section`만 바꾸면 서버는 오류 없이
법령명 검색 결과를 반환한다.

**차원 2: HTML 파서**
```python
if section == SearchSection.LAW_NAME:
    results = _parse_law_name_results(html)
else:
    results = _parse_article_search_results(html)
```

**차원 3: CLI → 내부 매핑**
```python
_SECTION_MAP = {
    "name": SearchSection.LAW_NAME,
    "body": SearchSection.ARTICLE_BODY,
    "title": SearchSection.ARTICLE_TITLE,
}
```

CLI 사용자는 "name/body/title"을 입력하고, 서버 고유의 탭 번호는 `search.py` 안에만 둔다.

---

## 6. 정규식으로 onclick 파싱 (Reverse-Engineering JavaScript Callbacks)

### 문제

law.go.kr는 데이터를 `href` 속성 대신 `onclick` JavaScript 함수 호출로 저장한다.

```html
<a onclick="lawInfoPop('286771','20260609','21784', '20261210', 'Y' ,'0','','','',''); return false;">
<!--                    lsiSeq   공포일     공포번호  시행일      현행 -->
```

여기서 lsiSeq, 시행일, 현행 여부를 추출한다. 함수 정의는 `lsSc.do` 페이지 안에 있으며
다섯 번째 인자의 이름은 `nwJoYnInfo`다. 시행 예정 법령은 `N`이고 목록에 별도 아이콘이 붙는다.

### 정규식 설계

```python
_LAW_INFO_POP = re.compile(
    r"lawInfoPop\(\s*'(\d+)'\s*,\s*'\d*'\s*,\s*'[^']*'\s*,"
    r"\s*'(\d*)'\s*,\s*'([YN]?)'"
)
```

- `\s*`: 인자 사이 공백 허용. 실제 응답도 `'Y' ,'0'`처럼 공백이 일정하지 않다.
- `'[^']*'`: 필요 없는 인자는 내용과 무관하게 건너뛴다.
- `(\d+)`, `(\d*)`, `([YN]?)`: lsiSeq, 시행일, 현행 여부를 캡처한다.

정규식의 핵심 원칙: **변할 수 있는 것은 유연하게, 변하지 않는 것은 엄격하게**.

### title 속성의 함정

조문 검색 결과의 `title`은 `법령명&amp;#13;[시행 ...] [법률 제21784호, ...]` 형태다.
이스케이프가 두 번 되어 파싱 후에도 문자열 `&#13;`이 그대로 남으므로 직접 구분자로 처리한다.

---

## 7. 조문 번호 정규화 (Article Number Normalization)

### 문제

사용자는 조문 번호를 "제250조", "250조", "250" 등 다양하게 입력한다.
서버 파싱 결과는 항상 "제250조" 형태다. 비교 전에 정규화가 필요하다.

### 구현

```python
def _normalize_article_number(number: str) -> str:
    match = re.fullmatch(
        r"제?([1-9][0-9]*)조?(?:의([1-9][0-9]*))?", re.sub(r"\s+", "", number)
    )
    if not match:
        raise InvalidArgsError(f"잘못된 조문 번호: {number!r} (예: 제2조, 2조의2)")
    main, branch = match.groups()
    return f"제{main}조" + (f"의{branch}" if branch else "")
```

`fullmatch`로 입력 전체를 검사한다. 앞부분만 맞춰 보면 `2조의2`가 `제2조`로 바뀌어
다른 조문을 반환할 수 있다.

이 함수는 입력과 서버 데이터 **양쪽에 모두 적용**한다.

```python
normalized = _normalize_article_number(article_number)  # 입력 정규화
for article in law_info.articles:
    if _normalize_article_number(article.number) == normalized:  # 비교 전 정규화
        return article
```

양쪽을 같은 형식으로 만든 뒤 비교하는 패턴은 **"정규화 후 비교(normalize-then-compare)"** 라 한다.
대소문자 비교, 유니코드 정규화 등에도 같은 원칙이 적용된다.

---

## 8. 버전 구분과 중복 제거 (Identity-Based Deduplication)

### 문제

검색 결과에는 이름이 같은 **현행 법령과 시행 예정 법령**이 함께 나온다. 또한 하나의 `lsiSeq`가
조항별 시행일에 따라 여러 행으로 나올 수 있다. 2026-12-25 관측 예:

| 법령명 | lsiSeq | 시행일 | 현행 |
|---|---|---|---|
| 근로기준법 | 286771 | 2026-12-10 | Y |
| 근로기준법 | 285279 | 2027-01-01 | N |
| 근로기준법 | 286771 | 2027-06-10 | N |

### 해결

**법령명 검색**은 `lsiSeq`마다 한 건만 남기며 현행 행을 우선한다. dict를 사용해 순서를 유지한다.

```python
previous = results.get(lsi_seq)
if previous and (previous.is_current or not is_current):
    continue
results[lsi_seq] = SearchResult(...)
```

**조문 검색**은 시행일에 따라 일치하는 조문이 다를 수 있으므로 `(lsiSeq, 시행일)`로 묶는다.

**이름 해석기**는 현행 법령을 앞으로 보낸 뒤 이름을 비교한다. `sorted`는 안정 정렬이므로
현행 법령끼리의 검색 순서는 바뀌지 않는다.

```python
results = sorted(response.results, key=lambda r: not r.is_current)
```

### 한계

중복을 합치므로 반환 건수가 `--max`보다 적을 수 있다. `total_count`와 `has_next`는 합치기 전
서버의 행 수를 기준으로 한다. 시행 예정 버전을 골라 본문을 조회하는 옵션은 없다.

---

## 9. SearchResponse — 값 객체 (Value Object)

### 개념

단순히 검색 결과 목록만 반환하면 총 건수, 현재 페이지, 다음 페이지 유무를 전달할 방법이 없다.
`SearchResponse`는 이 메타데이터를 결과와 함께 묶는 **값 객체(Value Object)**다.

```python
@dataclass
class SearchResponse:
    results: list          # SearchResult 또는 ArticleSearchResult
    total_count: int       # 서버가 알고 있는 전체 건수
    page: int              # 현재 페이지
    has_next: bool         # 다음 페이지 존재 여부
```

### has_next 계산

```python
has_next = (page * page_size) < total_count
```

`page=1`, `page_size=20`, `total_count=101`이면 `1*20=20 < 101`이므로 `has_next=True`.
서버에 추가 요청 없이 클라이언트가 자체적으로 다음 페이지 존재를 판단한다.

### 다형성 results

`results: list`는 `list[SearchResult]` 또는 `list[ArticleSearchResult]`를 담는다.
표시 로직에서 타입을 검사해 렌더러를 선택한다.

```python
if response.results and isinstance(response.results[0], ArticleSearchResult):
    display_article_search_results(response)
else:
    display_search_results(response)
```

Python 타입 시스템을 활용한다면 `Union[list[SearchResult], list[ArticleSearchResult]]`로
더 엄격하게 표현할 수 있지만, 현재 규모에서는 duck typing으로 충분하다.

---

## 10. 레이어드 아키텍처 (Layered Architecture)

### 구조

```
CLI 레이어        project/cli/commands.py, display.py
    ↓ 호출
도메인 레이어     project/law/search.py, parser.py, article.py, resolver.py
    ↓ 호출
인프라 레이어     project/core/http_client.py, cache.py
```

각 레이어의 책임:

| 레이어 | 책임 | 알면 안 되는 것 |
|--------|------|----------------|
| CLI | 사용자 입력 파싱, 출력 포맷팅 | HTTP 요청, HTML 파싱 |
| 도메인 | 비즈니스 로직 (검색, 파싱, 조문 추출) | UI 렌더링, 캐시 구현 |
| 인프라 | HTTP, 캐시, 재시도 | 법령 도메인 지식 |

### 의존성 방향

```
commands.py → search_laws(query, client)
                            ↑ HttpClient는 인프라 레이어 객체
              resolver.py → search_laws(query, client)
              parser.py   → client.get(), client.post()
```

`HttpClient`가 도메인 레이어로 주입(의존성 주입)된다. 도메인 코드는 "HTTP를 어떻게 하는가"를
알 필요 없이 `client.get(url)` 인터페이스만 사용한다.
이 덕분에 테스트에서 `HttpClient`를 mock으로 교체해 오프라인 단위 테스트가 가능하다.

---

## 11. 애플리케이션 레벨 에러 감지 (Application-Level Error Detection)

### 문제

law.go.kr는 파라미터가 잘못되거나 서버가 과부하 상태일 때 HTTP 상태 코드 500이 아닌
**HTTP 200**으로 응답하면서 본문에 에러 HTML을 담는다.

```
HTTP/1.1 200 OK
Content-Type: text/html
...
<div id="error500">현재 사용자가 많아 요청하신 페이지를 정상적으로 제공할 수 없습니다.</div>
```

`requests`의 `raise_for_status()`는 HTTP 상태 코드만 보므로, 이 에러를 전혀 감지하지 못한다.
초기 파서도 `#conScroll`이 없으면 그냥 빈 조문 목록을 반환해버렸다.

### 해결 패턴

파서 레이어에서 애플리케이션 레벨 에러를 명시적으로 감지한다.

```python
def _is_error_page(html: str) -> bool:
    """서버 과부하 에러 페이지(#error500) 여부 확인."""
    return HTMLParser(html).css_first("#error500") is not None
```

POST 결과를 받으면 즉시 에러 페이지인지 확인하고, 에러라면 재시도한다.

```python
for attempt, delay in enumerate([0] + _BODY_RETRY_DELAYS):
    if delay:
        time.sleep(delay)
    body_html = client.post(_LAW_BODY_URL, data=post_data)
    if not _is_error_page(body_html):
        break
    if attempt == len(_BODY_RETRY_DELAYS):
        raise NetworkError("서버 과부하로 법령 본문을 가져올 수 없습니다.")
```

### 빈 결과와 구조 변경 구분

"0건"은 사이트가 0건이라고 말했을 때만 정상 결과다. 예상한 요소가 없으면 조회 실패로 처리한다.

| 상황 | 처리 |
|---|---|
| 검색·본문이 `#error500` | `NetworkError` (종료 코드 1). 본문은 재시도 후 |
| 검색에 `#totCnt span` 숫자가 없음 | `ParseError` (종료 코드 2) |
| 건수는 있는데 해당 페이지의 목록을 읽지 못함 | `ParseError` |
| 본문에 `#conScroll`이 없음 (예: "기본정보 조회 실패" 스크립트) | `ParseError` |

2026년 개편 때 이 구분이 없어 모든 검색이 "결과 없음"으로 보였다([실패 사례 17](failure-case-study.md)).

### 설계 포인트

에러 감지를 `HttpClient`가 아닌 `parser.py`와 `search.py`에서 하는 이유: `HttpClient`는 HTTP 레이어만 안다.
"이 HTML이 에러인가"는 도메인 지식(law.go.kr의 에러 페이지 구조)이므로 파서 레이어의 책임이다.

만약 다양한 에러 페이지 패턴이 추가된다면 `_is_error_page`를 독립 모듈로 분리하면 된다.

---

## 12. 시행일 추출 (Effective Date Extraction)

### 문제

`lsInfoR.do` POST에는 정확한 `efYd`(시행일)가 필요하다. 공포일(`ancYd`)을 대신 보내면 두 날짜가
다른 법령에서 HTTP 200과 함께 "기본정보 조회 실패" 스크립트만 돌아온다.

### 추출 방법

메타 페이지(`lsInfoP.do`)의 hidden input `frm_efYd`에서 읽는다.

```python
meta = {
    "lsId": _val("lsId"),
    "ancYd": anc_yd,
    "efYd": _val("frm_efYd") or anc_yd,
}
```

같은 페이지의 `ancYd`는 `frm_ancYd`(빈 값)와 `ancYd`(실제 값)로 나뉘어 있다. 이름이 비슷한
필드가 여럿이면 값이 채워진 쪽을 응답에서 직접 확인해야 한다.

공포일은 최후의 대안이며, 틀렸을 때는 `#conScroll` 검사가 빈 결과 대신 오류로 알린다.
개편 전에는 시행일이 hidden input에 없어 `lsPopViewAll2()` 호출의 인자에서 추출했다
([실패 사례 8](failure-case-study.md)).

---

## 13. 픽스처 기반 오프라인 파서 테스트

### 개념

HTML 파서를 테스트할 때 매번 실제 HTTP 요청을 날리면 느리고 불안정하다.
law.go.kr가 HTML 구조를 바꾸면 파서가 깨지는데, 그것이 "파서 버그"인지 "서버 변경"인지
구분하기 어려워진다.

klaw는 **실제 서버 응답을 파일로 저장한 픽스처**를 단위 테스트에 사용한다.

```
tests/fixtures/
  search_results.html       ← 법령명 검색 응답 스냅샷
  search_results_jobody.html ← 조문내용 검색 응답 스냅샷
  search_results_jottl.html  ← 조문제목 검색 응답 스냅샷
  law_info.html              ← 법령 조문 조회 응답 스냅샷
```

```python
def test_parse_total_count():
    assert _parse_total_count(_fixture("search_results_jobody.html")) == 254
```

픽스처는 저장 당시의 구조만 보증한다. 사이트가 바뀌어도 오프라인 테스트는 계속 통과하므로,
배포 전에는 `pytest -m live`로 실제 사이트를 확인한다.

### 테스트 계층

| 테스트 유형 | 파일 | 네트워크 필요 | 속도 |
|-------------|------|:---:|:---:|
| 단위 테스트 | `test_search.py`, `test_parser.py` | 불필요 | 빠름 |
| CLI 테스트 | `test_cli.py` | 불필요 (mock) | 빠름 |
| 통합 테스트 | `test_integration.py` | 필요 | 느림 |
| E2E 테스트 | `test_e2e.py` | 필요 | 느림 |

`pytest -m live`로 통합/E2E 테스트만 선택 실행할 수 있다. 네트워크 없이 확인할 때는 `pytest -m "not live"`를 사용한다.

---

## 14. law.go.kr 법령명 검색의 형태소 매칭 특성

### 개념

전문 검색 엔진은 쿼리를 형태소로 분해한 뒤 역색인(inverted index)에서 매칭한다. 부분 문자열 포함 여부가 아니라 형태소 집합의 일치 여부로 결과를 반환한다.

### klaw의 발견

law.go.kr 법령명 검색 API는 **형태소 단위 매칭**을 사용하는 것으로 관측된다.

```
쿼리: "행정법"    → 형태소: [행정, 법]
법령: "행정기본법" → 형태소: [행정, 기본, 법]
```

"행정법"의 형태소가 "행정기본법"의 형태소에 모두 포함되지만, 서버는 이를 매칭하지 않는다. 반대로 "데이터기반행정 활성화에 관한 법률"은 "행정"이라는 형태소를 공유하여 반환된다.

```bash
# 실험 결과 (2026-03-17 관측)
script/klaw search "행정법" --json
# → "데이터기반행정 활성화에 관한 법률" 3건, "행정기본법" 0건

script/klaw search "행정기본법" --json
# → "행정기본법" 포함 4건 정상 반환
```

2026-12-25 재확인에서도 "행정법" 결과에 "행정기본법"은 없었다. 반환 건수와 법령명은 개정에 따라 달라진다.

### 설계 시사점

이 특성에서 두 가지 결론이 나온다.

**1. 법령명 검색은 정확한 공식 명칭을 사용해야 한다.**

약칭이나 법학 분야명("행정법", "형사법")은 공식 법령명과 다를 수 있다. 공식 명칭은 국가법령정보센터 기준이다.

| 의도한 검색 | 잘못된 쿼리 | 올바른 쿼리 |
|------------|------------|------------|
| 행정 일반법 | `행정법` | `행정기본법` |
| 형사 기본법 | `형사법` | `형법` |
| 헌법 소송법 | `헌법소송법` | `헌법재판소법` |

**2. 검색 결과가 없거나 기대와 다르면 법령명을 재추론하라.**

```python
# klaw 스킬 워크플로우 관점에서
# "행정법" 검색 실패 → "행정기본법"으로 재시도
# 공식 명칭 추론이 어려우면 키워드를 조문 본문(-s body)으로 검색
script/klaw search "행정의 원칙" -s body --json
```

### 역색인과 부분 문자열의 차이

```
부분 문자열 검색: "행정법" ⊆ "행정기본법" → 매칭
역색인 검색:     {행정, 법} ≠ {행정, 기본, 법} → 불일치 (서버 정책에 따라)
```

law.go.kr가 정확히 어떤 알고리즘을 사용하는지는 공개되지 않았다. 그러나 관측 결과는 단순 부분 문자열이 아니라 형태소 기반 역색인임을 강하게 시사한다. 이는 한국어 형태소 분석기(예: KoNLPy, mecab-ko)가 법령명을 어떻게 분해하느냐에 따라 매칭이 달라질 수 있음을 의미한다.

---

## 15. 한국 법령의 위임 체계 (Delegated Legislation Hierarchy)

### 개념

한국 법령은 **3단계 위임 체계**로 구성된다. 상위 법령은 원칙·금지·권리·의무를 정하고, 구체적 기준·절차·목록은 하위 법령으로 위임한다.

```
법률 (국회 제정)
  ↓ "대통령령으로 정한다"
시행령 (대통령령, 국무회의 심의)
  ↓ "총리령/부령으로 정한다"
시행규칙 (총리령 또는 각 부처 장관령)
  ↓ (필요시)
고시·훈령·예규 (행정규칙)
```

### klaw의 함의

klaw의 `search`·`show`·`article`은 **사용자가 지정한 법령만 조회**한다. 위임 체계를 자동으로 탐색하지 않는다.

```bash
# 청소년 보호법 제29조 — "대통령령으로 정하는" 4회 등장
script/klaw article "청소년 보호법" 제29조 --json
# → 위임 패턴 확인, 실제 목록 없음

# 시행령으로 이동
script/klaw article "청소년 보호법 시행령" 제5조 --json
# → 단란주점, 유흥주점, 노래연습장업 등 실제 목록 반환
```

### 위임 패턴 감지

조문 텍스트에서 다음 표현이 등장하면 하위 법령 탐색이 필요하다:

| 표현 | 위임 대상 |
|------|----------|
| `대통령령으로 정한다` | 시행령 |
| `총리령으로 정한다` | 총리령 시행규칙 |
| `부령으로 정한다` | 각부처 시행규칙 |
| `농림축산식품부령으로 정하는` | 농림부 시행규칙 |

### 시행령/시행규칙 탐색 방법

```bash
# 1. 법률명 + "시행령" 검색
script/klaw search "청소년 보호법 시행령" --json

# 2. show로 조문 목록 확인
script/klaw show "청소년 보호법 시행령" --json

# 3. 관련 키워드로 제목 필터링 후 조회
```

---

## 16. 별표 조회 (Annex Retrieval)

### 개념

한국 법령에서 **별표(別表)**는 법령의 일부로서 수치·기준·목록을 표 형태로 담고 있다.
조문은 "별표에서 정한 일수"처럼 참조만 하고, 실제 값은 별표에 있다.

### 조회 흐름

```
본문 HTML의 #conScroll span.pcf_cover  → 별표 번호·제목·seq·파일 링크
        ↓ 번호, 제목 또는 seq로 하나 선택
PDF 다운로드 (flDownload.do)
        ↓ pdftotext, 없으면 pypdf
text 필드
```

```bash
script/klaw annex "근로기준법" --json                  # 목록
script/klaw annex "근로기준법" "신체장해등급" --json   # 상세
```

`article`과 `text`는 별표 본문을 포함하지 않는다. `text`에는 별표 제목만 나올 수 있다.

### 한계

- PDF가 없거나 이미지로만 되어 있으면 `text`가 비거나 부정확할 수 있다.
- 텍스트 추출은 표의 행·열 관계를 보장하지 않는다. 수치는 반환된 원문 링크와 대조한다.
- 번호가 없는 별표는 `number`가 비어 있다. 이때는 제목이나 `seq`로 선택한다.
