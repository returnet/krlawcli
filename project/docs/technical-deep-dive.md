# 기술 심화 강의 — klaw 내부 구조와 설계 결정

> 이 문서는 klaw에 적용된 알고리즘, 자료구조, 아키텍처 패턴을 설명한다.
> Python, uv, requests, selectolax, typer, rich 같은 기본 기술 스택은 제외하고,
> "왜 이렇게 설계했는가"에 집중한다.

---

## 1. 세션 상태 재현 (Session State Replay)

### 개념

브라우저는 웹사이트와 상호작용하며 상태를 축적한다: 쿠키, 세션 ID, 서버가 발급한 토큰 등.
`requests`는 이 상태를 자동으로 만들어주지 않는다. 스크래퍼는 브라우저가 하는 상태 초기화 과정을
수동으로 재현해야 한다.

### klaw의 적용

law.go.kr 검색은 두 가지 상태가 필요하다.

```
상태 1: JSESSIONID (서버가 GET 요청에 응답하며 Set-Cookie로 발급)
상태 2: PCID (클라이언트 JavaScript가 생성: timestamp * 10^13 + random 10자리)
```

```python
# 상태 1 획득: GET 요청을 날리면 Session 객체가 자동으로 쿠키를 보관
client.get(_SEARCH_PAGE_URL, params={"query": query}, use_cache=False)

# 상태 2 재현: JS 로직을 Python으로 구현
pcid = str(int(time.time() * 1000)) + str(random.randint(1_000_000_000, 9_999_999_999))
client.set_cookie("PCID", pcid, domain="www.law.go.kr")
```

`requests.Session()`이 쿠키 저장소(CookieJar)를 내부적으로 유지하므로, 이후의 POST 요청에는
두 쿠키가 자동으로 포함된다.

### 설계 포인트

`HttpClient`가 `requests.Session`을 래핑하는 이유가 여기 있다. 단순히 `requests.get()`을 쓰면
요청마다 새 세션이 생겨 JSESSIONID가 유지되지 않는다.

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
klaw는 클래스 계층 없이 **Enum + 조건 분기**로 가벼운 전략 패턴을 구현한다.

### 구조

```python
class SearchSection(str, Enum):
    LAW_NAME = "lawNm"
    ARTICLE_BODY = "joBody"
    ARTICLE_TITLE = "joTtl"
```

`SearchSection`은 세 가지 차원에서 분기를 제어한다.

**차원 1: POST 파라미터**
```python
if section == SearchSection.LAW_NAME:
    base_data.update({"p18": "0", "p19": "1,3", "lsType": "null", "p9": "2,4"})
else:
    base_data.update({"p2": "2,3", "lsAstMode": "1"})
```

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

CLI 사용자는 "name/body/title" 같은 사람이 읽기 쉬운 값을 입력하고,
내부적으로는 서버가 기대하는 "lawNm/joBody/joTtl"으로 변환된다.

`SearchSection(str, Enum)`에서 `str`을 상속하는 이유: POST data의 `"section"` 키에 직접 `section.value` 없이 사용할 수 있고, JSON 직렬화도 자연스럽다.

---

## 6. 정규식으로 onclick 파싱 (Reverse-Engineering JavaScript Callbacks)

### 문제

law.go.kr는 데이터를 `href` 속성 대신 `onclick` JavaScript 함수 호출로 저장한다.

```html
<a onclick="lsViewWideAll('284025','20260312','liBgcolor0',$(this),'3','0','Y','81')">
```

이 문자열에서 lsiSeq(`284025`)를 추출해야 한다.

### 정규식 설계

```python
# lsViewWideAll: 첫 번째 인자가 lsiSeq
re.search(r"lsViewWideAll\s*\(\s*['\"](\d+)['\"]", onclick)

# fLsListView: 두 번째 인자가 lsiSeq (첫 번째는 DOM ID)
re.search(
    r"fLsListView\s*\(\s*['\"][^'\"]*['\"]\s*,\s*['\"](\d+)['\"]",
    onclick
)
```

패턴 분해:
- `\s*` : 공백 허용 (코드 포맷 차이 흡수)
- `['\"]` : 작은따옴표·큰따옴표 모두 허용
- `[^'\"]*` : 첫 번째 인자 전체 스킵 (길이 무관)
- `(\d+)` : 숫자로만 구성된 캡처 그룹 (lsiSeq)

정규식의 핵심 원칙: **변할 수 있는 것은 유연하게, 변하지 않는 것은 엄격하게**.
`lsViewWideAll`이라는 함수명은 고정이므로 리터럴로, 인자 사이 공백은 가변이므로 `\s*`로 처리한다.

---

## 7. 조문 번호 정규화 (Article Number Normalization)

### 문제

사용자는 조문 번호를 "제250조", "250조", "250" 등 다양하게 입력한다.
서버 파싱 결과는 항상 "제250조" 형태다. 비교 전에 정규화가 필요하다.

### 구현

```python
def _normalize_article_number(number: str) -> str:
    number = number.strip()
    # 이미 정규 형식
    if re.match(r"^제\d+조", number):
        return number
    # "250조" 또는 "250"
    match = re.match(r"^(\d+)조?", number)
    if match:
        return f"제{match.group(1)}조"
    return number  # 파악 불가 → 원본 반환
```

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

## 8. lsiSeq 기반 중복 제거 (Identity-Based Deduplication)

### 문제

law.go.kr 검색 결과에는 같은 법령의 **여러 연혁 버전**이 함께 반환된다.
"형법"을 검색하면 현행 형법(lsiSeq=284025), 이전 개정 형법(lsiSeq=278xxx) 등이 모두 나온다.

### 해결

서버의 canonical ID인 `lsiSeq`를 기준으로 중복을 제거한다.

```python
# 중복 lsiSeq 제거 (연혁 버전 중복 방지)
if any(r.lsi_seq == lsi_seq for r in results):
    continue
results.append(SearchResult(...))
```

`any()` + 리스트 순회는 O(n²)이지만, 검색 결과가 최대 100건이므로 실용적으로 충분하다.
결과가 수천 건이라면 `seen_seqs: set[str]`을 별도로 유지하는 것이 O(n)이라 더 효율적이다.

### 설계 포인트

중복 제거를 **데이터 수집 시점**에 하는 이유: 파싱이 완료된 후 별도로 deduplicate하면
파싱에 이미 시간이 소모되고 결과 리스트를 다시 순회해야 한다.
삽입 시점에 체크하면 한 번의 순회로 처리된다.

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
파서도 `#conScroll`이 없으면 그냥 빈 조문 목록을 반환해버렸다.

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

### 설계 포인트

에러 감지를 `HttpClient`가 아닌 `parser.py`에서 하는 이유: `HttpClient`는 HTTP 레이어만 안다.
"이 HTML이 에러인가"는 도메인 지식(law.go.kr의 에러 페이지 구조)이므로 파서 레이어의 책임이다.

만약 다양한 에러 페이지 패턴이 추가된다면 `_is_error_page`를 독립 모듈로 분리하면 된다.

---

## 12. JavaScript 파라미터 리버스 엔지니어링 (JS Parameter Extraction)

### 문제

`lsInfoR.do` POST에 필요한 `efYd`(시행일)가 hidden input 필드에 없고,
페이지의 JavaScript 함수 호출 안에만 존재한다.

```javascript
// lsInfoP.do HTML 내 script 태그
lsPopViewAll2('269957', '', '', '20250919', 'Y', '', '010202', '0');
//              lsiSeq   joNo joBrNo  efYd    efYn ...
```

### 추출 방법

JavaScript 함수 호출을 정규식으로 파싱한다.

```python
def _extract_ef_yd(html: str, fallback: str) -> str:
    """lsPopViewAll2(lsiSeq, joNo, joBrNo, efYd, ...) 4번째 인자를 추출."""
    match = re.search(
        r"lsPopViewAll2\s*\(\s*'[0-9]+'\s*,\s*'[^']*'\s*,\s*'[^']*'\s*,\s*'([0-9]{8})'",
        html,
    )
    return match.group(1) if match else fallback
```

패턴 설계 원칙:
- 각 인자는 `'[^']*'` 패턴으로 건너뛴다 (길이 무관, 따옴표 이스케이프 없음 가정)
- 목표 인자(4번째)는 `'([0-9]{8})'`로 정확히 8자리 날짜 형식만 캡처
- 매칭 실패 시 `ancYd`를 폴백으로 사용 (공포일 = 시행일인 법령은 기존 방식이 맞으므로)

### 적용 패턴

`_extract_meta` 함수에서 hidden input과 JS 호출을 모두 참조한다.

```python
meta = {
    "lsId": _val("lsId"),          # hidden input에서
    "ancYd": _val("ancYd"),        # hidden input에서
    "efYd": _extract_ef_yd(html, anc_yd),  # JS 호출에서 (폴백: ancYd)
}
```

이처럼 서버 HTML에서 데이터를 추출할 때는 **hidden input이 전부가 아니다**.
JavaScript 변수, 함수 호출 인자, `data-*` 속성 등 다양한 위치를 탐색해야 한다.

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
  law_info.html              ← 법령 조문 조회 응답 스냅샷
```

```python
def test_parse_total_count():
    html = (FIXTURE_DIR / "search_results_jobody.html").read_text()
    count = _parse_total_count(html)
    assert count == 101  # 픽스처의 실제 값
```

### 테스트 계층

| 테스트 유형 | 파일 | 네트워크 필요 | 속도 |
|-------------|------|:---:|:---:|
| 단위 테스트 | `test_search.py`, `test_parser.py` | 불필요 | 빠름 |
| CLI 테스트 | `test_cli.py` | 불필요 (mock) | 빠름 |
| 통합 테스트 | `test_integration.py` | 필요 | 느림 |
| E2E 테스트 | `test_e2e.py` | 필요 | 느림 |

`pytest -m live`로 통합/E2E 테스트만 선택 실행할 수 있다. CI에서는 `live` 마크 제외 테스트만 돌린다.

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

## 16. 별표·서식의 파싱 불가 (Attached Table Parsing Limitation)

### 개념

한국 법령에서 **별표(別表)**는 법령의 일부로서 수치·기준·목록을 표 형태로 담고 있다. 조문 본문은 "별표에서 정한 기준에 따른다"와 같이 별표를 참조하고, 실제 값은 별표에 있다.

```
제80조 (장해보상)
  "평균임금에 별표에서 정한 일수를 곱한 금액..."
              ↓
         [별표] 신체장해등급별 보상일수표
         ┌────────────┬──────┐
         │ 장해등급   │ 일수 │
         ├────────────┼──────┤
         │ 제1급      │ 1340 │
         │ ...        │ ...  │
         └────────────┴──────┘
```

### klaw의 한계

파서는 `#conScroll` DOM 영역을 파싱한다. law.go.kr에서 별표는 이 영역 밖에 위치하거나 별도 서버 요청으로 제공된다.

```python
# parser.py의 _extract_full_text
def _extract_full_text(tree: HTMLParser) -> str:
    content = tree.css_first("#conScroll")  # 별표 영역 포함 안 됨
    if content:
        return content.text(strip=True, separator="\n")
    return ""
```

검증:

```bash
script/klaw article 근로기준법 제80조 --json
# text: "...별표에서 정한 일수를 곱한..." (별표 내용 없음)

script/klaw text 근로기준법 --json | python3 -c "
import json, sys
data = json.load(sys.stdin)
print('장해등급' in data['full_text'])  # False
"
```

### 영향 범위

별표를 참조하는 대표적 조문 유형:
- 장해보상 일수 기준 (근로기준법, 산업재해보상보험법)
- 과태료·과징금 부과 기준표 (각종 행정법)
- 물질별 허용 기준값 (식품위생법, 환경법)
- 별지 서식 양식 (행정절차법 관련)

### 대응 방법

별표 내용은 law.go.kr 원문 페이지에서 직접 확인해야 한다. klaw 응답에서 `text`에 "별표" 참조가 있으면 사용자에게 한계를 명시한다.

```
"[알림] 해당 조문은 '별표'를 참조하고 있으나, klaw는 별표 내용을
조회할 수 없습니다. 상세 기준은 law.go.kr에서 직접 확인하시기 바랍니다."
```
