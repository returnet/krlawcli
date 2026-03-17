# 실패 사례 연구 — klaw 개발 과정에서 배운 것들

> 이 문서는 klaw를 개발하면서 실제로 마주친 실패와 그 해결 과정을 기록한다.
> 같은 실수를 반복하지 않기 위해, 그리고 웹 스크래핑과 CLI 도구 개발을 배우는 사람에게
> 현실적인 가이드를 제공하기 위해 작성되었다.

---

## 1. "HTML을 바로 파싱하면 되지 않나?" — JavaScript 렌더링의 함정

### 문제

law.go.kr의 법령 조회 페이지를 `requests.get()`으로 가져와 파싱했더니 조문이 하나도 없었다.

```python
# 이렇게 하면 안 된다
html = requests.get("https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=284025").text
tree = HTMLParser(html)
articles = tree.css("div.lawcon")  # 결과: []
```

브라우저에서는 분명히 조문이 보이는데, 파싱 결과는 텅 비어 있었다.

### 원인

law.go.kr는 **Two-Phase 로딩** 구조다.

```
1. GET lsInfoP.do  →  메타 페이지 (hidden input에 파라미터 포함)
                       ↓ lsId, lsNm, ancYd, ancNo, chrClsCd 추출
2. POST lsInfoR.do →  실제 조문 HTML (AJAX 응답)
```

첫 번째 GET으로 받은 HTML에는 조문이 없다. JavaScript가 hidden input의 값을 읽어 AJAX POST를 날린 결과가 실제 조문이다. `requests`는 JavaScript를 실행하지 않으므로, 이 과정을 수동으로 재현해야 한다.

### 해결

```python
# Step 1: 메타 페이지에서 hidden input 값 추출
meta_html = client.get(_LAW_INFO_URL, params={"lsiSeq": lsi_seq})
meta = _extract_meta(meta_html, lsi_seq)  # lsId, lsNm, ancYd 등

# Step 2: 실제 조문 HTML AJAX 요청 재현
body_html = client.post(_LAW_BODY_URL, data={
    "lsiSeq": lsi_seq,
    "lsId": meta["lsId"],
    "lsNm": meta["lsNm"],
    ...
})
```

### 교훈

> 브라우저 DevTools의 Network 탭을 열고 실제 요청 흐름을 먼저 파악하라.
> `requests`로 스크래핑하기 전에 "이 페이지의 데이터가 어떤 HTTP 요청으로 도착하는가"를 확인해야 한다.
> 브라우저의 Fetch/XHR 필터로 AJAX 요청을 식별하는 것이 첫 번째 단계다.

---

## 2. "쿠키 하나면 되겠지" — JSESSIONID + PCID 이중 인증

### 문제

법령 검색 AJAX 엔드포인트(`lsScListR.do`)를 직접 POST하면 빈 결과가 반환됐다.

```python
# 이렇게 하면 빈 결과
html = requests.post(
    "https://www.law.go.kr/LSW/lsScListR.do",
    data={"q": "형법", "section": "lawNm", ...}
).text
# 결과: 빈 HTML
```

### 원인

법령 검색은 **두 가지 쿠키**가 모두 있어야 결과를 반환한다.

| 쿠키 | 생성 방법 | 역할 |
|------|----------|------|
| `JSESSIONID` | GET 요청으로 서버가 자동 발급 | 서버 세션 식별 |
| `PCID` | 클라이언트 JavaScript가 생성 | 클라이언트 식별 (봇 탐지 우회) |

브라우저는 페이지 진입 시 JavaScript가 `PCID = timestamp + random`을 생성해 쿠키로 설정한다.
`requests`는 이 JavaScript를 실행하지 않으므로, PCID가 없는 채로 POST가 날아가고 서버는 빈 결과를 반환한다.

### 해결

```python
# Step 1: GET으로 JSESSIONID 획득
client.get(_SEARCH_PAGE_URL, params={"query": query, "menuId": "1"}, use_cache=False)

# Step 2: JavaScript가 하는 일을 Python으로 재현
pcid = str(int(time.time() * 1000)) + str(random.randint(1_000_000_000, 9_999_999_999))
client.set_cookie("PCID", pcid, domain="www.law.go.kr")

# Step 3: 이제 POST가 정상 작동
html = client.post(_SEARCH_LIST_URL, data={...})
```

### 교훈

> 서버가 "이 요청이 사람인지 봇인지"를 판단할 때 쿠키를 활용한다.
> 빈 결과나 에러가 반환된다면 요청 헤더와 쿠키를 브라우저 요청과 비교하라.
> `PCID`처럼 "JavaScript가 생성하는 클라이언트 ID" 패턴은 법적·기술적으로 회피 대상이 아니라
> 재현 대상이다.

---

## 3. "텍스트에서 법령명을 뽑으면 되겠지" — 부분 매칭의 함정

### 문제

검색 결과에서 법령명을 파싱할 때 `<strong>` 태그 안의 텍스트를 사용했더니,
"군형법"이 "형법"으로 잘못 파싱됐다.

```python
# 잘못된 방법
strong = item.css_first("strong.tbl_tx_type")
law_name = strong.text()  # "형법" ← "군형법" 검색에서 강조된 부분만 반환
```

### 원인

`<strong class="tbl_tx_type">` 태그는 **검색 키워드와 일치하는 부분**만 감싼다.

```html
<!-- "형법" 검색 시 HTML -->
<span class="tx">2. &nbsp;군<strong class="tbl_tx_type">형법</strong></span>
```

"군형법"에서 검색어 "형법"만 `<strong>`으로 감싸져 있다. `strong.text()`를 쓰면 "형법"이 반환된다.

### 해결

`<a>` 태그의 `title` 속성을 사용한다. `title`에는 완전한 법령명이 들어 있다.

```python
# 올바른 방법
title = a.attributes.get("title", "")   # "군형법\n[시행 2022. 7. 1.] ..."
law_name = title.split("\n")[0].strip() # "군형법"
```

`\n`으로 split해 첫 줄만 취하는 이유: title 속성 두 번째 줄부터 시행일·법률번호 정보가 붙는다.

### 교훈

> 하이라이팅(강조) 목적의 태그는 원본 데이터가 아니다.
> 서버가 제공하는 원본 속성값(`title`, `data-*`, `href`)이 더 신뢰할 수 있다.
> 파싱 전에 "이 태그는 표시 목적인가, 데이터 목적인가"를 구분하라.

---

## 4. "검색 섹션만 바꾸면 되겠지" — 완전히 다른 HTML 구조

### 문제

`section=lawNm`(법령명 검색)에서 사용하던 파서를 `section=joBody`(조문내용 검색)에 그대로 적용했다.

```python
# 이렇게 하면 joBody 결과에서 빈 배열
results = _parse_law_name_results(html)  # []
```

### 원인

law.go.kr는 검색 섹션에 따라 **완전히 다른 HTML 구조**를 반환한다.

**lawNm 결과:**
```html
<li id="liBgcolor0" class="on">
  <a onclick="lsViewWideAll('284025', ...)">...</a>
</li>
```

**joBody 결과:**
```html
<li class="left_li">
  <a onclick="fLsListView('item1', '284025', ...)">...</a>
  <dl class="dep02"><dd>
    <a onclick="fJoView(...)">1. 제250조(살인, 존속살해)</a>
  </dd></dl>
</li>
```

클래스명이 다르고(`liBgcolor0` vs `left_li`), onclick 함수가 다르고(`lsViewWideAll` vs `fLsListView`),
중첩 구조도 다르다. 같은 파서로 처리할 수 없다.

실제로 서버에 요청해서 응답을 브라우저 DevTools로 확인한 후에야 이 구조 차이를 파악했다.

### 해결

섹션별로 파서를 분리했다.

```python
if section == SearchSection.LAW_NAME:
    results = _parse_law_name_results(html)   # lsViewWideAll 기반
else:
    results = _parse_article_search_results(html)  # fLsListView + fJoView 기반
```

joBody/joTtl 전용 파서는 `fLsListView`의 두 번째 인자에서 lsiSeq를 추출하고,
`dl.dep02 dd a` 에서 매칭된 조문 목록을 추출한다.

### 교훈

> 같은 API 엔드포인트라도 파라미터에 따라 응답 구조가 완전히 달라질 수 있다.
> "이 파라미터를 바꾸면 같은 구조로 더 많은 데이터가 온다"는 가정은 위험하다.
> 각 케이스마다 실제 응답을 확인하고, 독립된 파서를 작성하는 것이 안전하다.

---

## 5. "정규식으로 onclick에서 뽑으면 되겠지" — 인자 순서의 함정

### 문제

`fLsListView` onclick에서 lsiSeq를 추출할 때 처음에는 첫 번째 인자를 사용했다.

```python
# 잘못된 방법 — 첫 번째 인자는 item ID ("item1")
match = re.search(r"fLsListView\s*\(\s*['\"](\d+)['\"]", onclick)
```

결과: `item1`, `item2` 같은 DOM ID가 추출됐다.

### 원인

`fLsListView` 함수 시그니처:
```javascript
fLsListView('item1', '284025', '3', '20260312', '')
//           ↑ DOM ID  ↑ lsiSeq
```

첫 번째는 DOM 엘리먼트 ID이고, 두 번째가 실제 lsiSeq다. 첫 번째 인자가 숫자처럼 보이지 않아
정규식이 매칭에 실패하거나, 숫자인 경우 잘못된 ID를 추출했다.

### 해결

두 번째 인자를 명시적으로 추출하도록 정규식을 수정했다.

```python
# 올바른 방법 — 두 번째 인자(lsiSeq) 추출
match = re.search(
    r"fLsListView\s*\(\s*['\"][^'\"]*['\"]\s*,\s*['\"](\d+)['\"]",
    onclick
)
```

`[^'\"]*` 로 첫 번째 인자를 통째로 건너뛰고, 쉼표 뒤의 두 번째 인자를 캡처한다.

### 교훈

> onclick/href에서 JavaScript 함수 인자를 추출할 때는 함수 시그니처를 먼저 확인하라.
> 브라우저 콘솔에서 `fLsListView.toString()`을 실행하거나,
> `lsSc.do` 페이지의 JS 파일에서 함수 정의를 찾아 인자 의미를 파악해야 한다.

---

## 6. "total_count를 응답에서 뽑으면 되겠지" — 숨겨진 DOM 요소

### 문제

검색 결과 총 건수를 파싱하려 했으나, 응답 HTML에서 찾을 수 없었다.

```python
# 처음 시도 — 실패
count_el = tree.css_first(".result-count")  # None
count_el = tree.css_first("[data-total]")   # None
```

### 원인

law.go.kr는 총 건수를 `#readNumDiv`라는 div 안에 `<strong>` 태그로 넣는다.

```html
<div id="readNumDiv">총 <strong>101</strong>건</div>
```

이 요소는 페이지의 눈에 띄지 않는 위치에 있고, 일반적인 "count", "total" 같은 클래스명이 없다.
실제 응답 HTML을 파일로 저장해 직접 열어보고 나서야 발견할 수 있었다.

### 해결

```python
def _parse_total_count(html: str) -> int:
    tree = HTMLParser(html)
    strong = tree.css_first("#readNumDiv strong")
    if not strong:
        return 0
    text = strong.text(strip=True).replace(",", "")  # "1,234" → "1234"
    try:
        return int(text)
    except ValueError:
        return 0
```

콤마 제거(`replace(",", "")`)가 필요한 이유: 1000건 이상이면 "1,234" 형식으로 반환된다.

### 교훈

> 알 수 없는 데이터는 일단 응답 HTML 전체를 파일로 저장하고 브라우저로 열어보라.
> `Ctrl+F`로 기대하는 숫자나 텍스트를 검색하면 어느 태그에 있는지 바로 찾을 수 있다.
> 숫자 파싱 시 천단위 콤마는 자주 있는 함정이다.

---

## 7. "구버전 API 형식으로 짜면 되겠지" — SearchResponse 도입과 하위 호환성

### 문제

`search_laws`가 처음에 `list[SearchResult]`를 반환하도록 설계되었다.
페이지네이션과 총 건수가 추가되면서, 기존 인터페이스를 그대로 두면 이 메타데이터를 전달할 방법이 없었다.

```python
# 기존 시그니처
def search_laws(query, client, max_results=20) -> list[SearchResult]:
    ...

# resolver.py가 이렇게 호출하고 있었다
results = search_laws(law_name, client, max_results=20)
if not results:
    raise LawNotFoundError(...)
for result in results:  # list처럼 순회
    ...
```

반환 타입을 `SearchResponse`로 바꾸자, `len(results)`, `for result in results` 같은
기존 코드가 전부 TypeError를 냈다.

### 해결

반환 타입을 `SearchResponse`로 변경하면서 호출하는 모든 곳을 함께 수정했다.

- `resolver.py`: `response.results`로 결과 목록 접근
- `test_integration.py`: `response.results`로 수정
- `test_e2e.py`: JSON 출력이 `list` → `{"results": [...]}` 구조로 변경됨을 반영
- `test_cli.py`: mock 반환값을 `SearchResponse`로 교체

핵심은 **인터페이스 변경 시 호출 지점 전수 조사**다. 파이썬은 타입 에러를 런타임에야 알려주므로,
테스트가 이 문제를 잡아줬다.

### 교훈

> 반환 타입을 바꿀 때는 grep으로 모든 호출 지점을 찾아 함께 수정하라.
> `git grep "search_laws"` 한 번이면 충분히 찾을 수 있었다.
> 타입 어노테이션(`-> list[SearchResult]`)은 이런 인터페이스를 명시적으로 드러내므로,
> 변경 시 어디가 깨지는지 빠르게 파악할 수 있다.

---

## 요약: 반복되는 패턴

| 실패 유형 | 본질 | 예방법 |
|-----------|------|--------|
| AJAX 미확인 | 브라우저 렌더링과 `requests` 결과 혼동 | DevTools Network 탭 먼저 확인 |
| 쿠키 누락 | JS 생성 클라이언트 상태 미재현 | 요청 헤더/쿠키를 브라우저와 비교 |
| 하이라이트 태그 사용 | 표시용 태그를 데이터 소스로 오해 | `title`, `data-*` 속성 우선 |
| 섹션별 HTML 구조 차이 | "같은 엔드포인트 = 같은 구조" 가정 | 각 케이스 응답을 직접 확인 |
| JS 함수 인자 순서 오파악 | 함수 시그니처 미확인 | 브라우저 콘솔에서 함수 정의 확인 |
| 숨겨진 DOM 요소 | CSS 셀렉터 추측 | HTML 파일 저장 후 브라우저로 검색 |
| 인터페이스 변경 미전파 | 호출 지점 부분 수정 | grep으로 전수 조사 + 테스트 |
