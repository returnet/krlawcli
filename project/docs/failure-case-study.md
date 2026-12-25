# 실패 사례 연구 — klaw 개발 과정에서 배운 것들

> 이 문서는 klaw를 개발하면서 실제로 마주친 실패와 그 해결 과정을 기록한다.
> 같은 실수를 반복하지 않기 위해, 그리고 웹 스크래핑과 CLI 도구 개발을 배우는 사람에게
> 현실적인 가이드를 제공하기 위해 작성되었다.
>
> 1~16번의 코드와 HTML은 당시 기록이다. 2026년 사이트 개편으로 2·4·5·6·8번의 엔드포인트와 추출 방법은
> 더 이상 쓰지 않으며(17번), 15번의 별표는 `annex` 명령으로 조회할 수 있다.
> 현재 구조는 [기술 해설](technical-deep-dive.md)을 참조한다.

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

---

## 8. "ancYd를 efYd로 쓰면 되겠지" — 공포일과 시행일의 차이

### 문제

일부 법령(예: 식품 등의 표시·광고에 관한 법률)에서 `show` 명령이 항상 `articles: []`를 반환하고,
`article` 명령이 종료코드 3으로 실패했다. 다른 법령(형법 등)은 정상 동작하는데 특정 법령만 실패했다.

```bash
script/klaw show "식품 등의 표시ㆍ광고에 관한 법률" --json
# {"law_name": "...", "lsiSeq": "...", "articles": []}  ← 빈 결과
```

### 원인

`fetch_law_info`에서 `lsInfoR.do` POST 데이터를 구성할 때 `efYd`를 `ancYd`(공포일)와 동일하게 설정했다.

```python
# 버그 있는 코드
post_data = {
    "ancYd": meta["ancYd"],   # 예: "20250318"
    "efYd": meta["ancYd"],    # ← ancYd를 그대로 사용 (잘못됨)
    ...
}
```

그런데 법률은 공포 즉시 시행되지 않는 경우가 많다. 예를 들어:

- **공포일(ancYd)**: 2025-03-18
- **시행일(efYd)**: 2025-09-19

서버는 `efYd`가 틀리면 HTTP 200으로 응답하되, 본문 대신 `#error500` 에러 페이지를 반환한다.
파서는 `#error500`을 감지하지 못하고 조문이 없는 것으로 처리해 빈 배열을 반환했다.

이 버그가 형법에서는 발생하지 않은 이유: 형법처럼 공포일과 시행일이 같은 법령은 우연히 올바른 `efYd`가 전달됐다.

### 디버깅 과정

```python
# 에러 페이지 감지
body_html = client.post(_LAW_BODY_URL, data=post_data)
tree = HTMLParser(body_html)
print(tree.css_first("#error500") is not None)  # True — 빈 조문의 원인!
```

`#error500` div가 있으면 서버가 과부하/파라미터 오류 페이지를 반환한 것이다.

실제 `efYd`는 메타 HTML의 JavaScript 호출에서 찾을 수 있었다.

```javascript
// lsInfoP.do HTML 안에 있는 JS
lsPopViewAll2('269957', '', '', '20250919', 'Y', '', '010202', '0');
//                               ↑ 4번째 인자가 efYd (시행일)
```

### 해결

메타 HTML에서 `lsPopViewAll2()` 4번째 인자를 정규식으로 추출한다.
없으면 `ancYd`를 폴백으로 사용한다.

```python
def _extract_ef_yd(html: str, fallback: str) -> str:
    match = re.search(
        r"lsPopViewAll2\s*\(\s*'[0-9]+'\s*,\s*'[^']*'\s*,\s*'[^']*'\s*,\s*'([0-9]{8})'",
        html,
    )
    return match.group(1) if match else fallback
```

추가로 `_is_error_page()` 함수와 재시도 로직을 추가해, 서버 과부하로 에러 페이지가 반환될 때
자동으로 재시도하도록 했다.

```python
for attempt, delay in enumerate([0] + _BODY_RETRY_DELAYS):
    if delay:
        time.sleep(delay)
    body_html = client.post(_LAW_BODY_URL, data=post_data)
    if not _is_error_page(body_html):
        break
    if attempt == len(_BODY_RETRY_DELAYS):
        raise NetworkError("서버 과부하로 법령 본문을 가져올 수 없습니다. 잠시 후 다시 시도하세요.")
```

### 교훈

> "같은 엔드포인트가 같은 법령에서는 잘 되는데 특정 법령만 실패"하면, 파라미터 중 하나가
> 법령마다 다른 값을 가져야 할 가능성이 높다.
>
> HTTP 200 응답도 항상 성공을 의미하지 않는다. 서버는 에러를 HTTP 상태 코드 대신
> 본문(body)에 담아 200으로 반환하는 경우가 있다. 파서에 "에러 페이지 감지" 로직을 추가하라.

---

## 9. "p.pty1_p4만 있으면 조문 전체를 뽑겠지" — 숨겨진 CSS 클래스

### 문제

`article` 명령이 조문 본문을 반환하는데, "다음 각 호의 어느 하나에 해당하는 자는 ... 에 처한다." 로
끝나고 구체적인 각 호 목록이 모두 빠져 있었다.

```bash
script/klaw article "사료관리법" 제34조 --json
# "text": "다음 각 호의 어느 하나에 해당하는 자는 1년 이하의 징역 ... 에 처한다."
# 각 호 목록이 없음!
```

### 원인

`_extract_article_text`가 파싱하는 CSS 클래스가 불완전했다.

```python
# 버그: p.pty1_de2h 누락
for p in lawcon.css("p.pty1_p4, p.pty1_de2_1, p.pty1_de2"):
    ...
```

실제 HTML을 확인해보니 각 호 항목들은 `p.pty1_de2h` 클래스를 사용하고 있었다.

```html
<!-- 조문 본문: p.pty1_p4 -->
<p class="pty1_p4">다음 각 호의 어느 하나에 해당하는 자는 ...</p>
<!-- 각 호 목록: p.pty1_de2h (누락되어 있었음) -->
<p class="pty1_de2h">1.제13조제1항을 위반하여 ...</p>
<p class="pty1_de2h">2.제13조제2항을 위반하여 ...</p>
```

### 해결

셀렉터에 `p.pty1_de2h` 추가.

```python
for p in lawcon.css("p.pty1_p4, p.pty1_de2_1, p.pty1_de2, p.pty1_de2h"):
    ...
```

### 교훈

> HTML 구조를 직접 확인하지 않고 "이 클래스면 충분하겠지"라고 가정하지 마라.
> 법령 HTML은 조문 유형(본문, 항, 호, 목)에 따라 CSS 클래스가 다르다.
> 특정 조문의 본문이 잘려 보이면 즉시 해당 pgroup의 `<p>` 태그 클래스를 전수 출력해보라.
>
> ```python
> for p in pgroup.css("p"):
>     print(p.attributes.get("class"), p.text(strip=True)[:60])
> ```

---

## 10. "행정법이라고 검색하면 되겠지" — 법학 분야명과 법령명의 불일치

### 문제

사용자가 "행정법에서 모순이 생기면 어떤 기준을 따르나?"라는 질의를 입력했다. 스킬 가이드대로 먼저 법령명을 검색했다.

```bash
script/klaw search "행정법" --json
```

결과:

```json
{
  "results": [
    {"law_name": "데이터기반행정 활성화에 관한 법률", ...},
    {"law_name": "데이터기반행정 활성화에 관한 법률 시행령", ...},
    {"law_name": "데이터기반행정 활성화에 관한 법률 시행규칙", ...}
  ],
  "total_count": 3
}
```

"행정기본법"이 없다. 행정에 관한 기본 원칙을 규율하는 법이 "행정기본법"이라는 사실을 알아야만 올바른 검색어를 쓸 수 있다.

### 원인

law.go.kr의 법령명 검색은 단순 부분 문자열 매칭이 아니다. "행정법"을 검색하면 "행정기본법"이 아닌, "행정"을 포함하는 다른 법령명이 반환된다. 이는 서버가 **형태소 분석 또는 역색인** 기반으로 매칭하기 때문으로 추정된다.

```
"행정법" → 형태소: 행정 + 법
"행정기본법" → 형태소: 행정 + 기본 + 법
```

"행정법"과 "행정기본법"은 형태소 집합이 다르다. 서버는 "기본"을 필수 매칭 형태소로 보지 않아 "행정법"이 "행정기본법"을 포함하지 않는다.

### 올바른 접근

법학에서 쓰는 분야명("행정법", "민사법", "형사법")과 실제 법령명은 다를 수 있다.

| 분야명 (검색 실패) | 실제 법령명 (검색 성공) |
|-------------------|------------------------|
| 행정법 | 행정기본법 |
| 형사법 | 형법 |
| 민사법 | 민법 |
| 헌법소송법 | 헌법재판소법 |

분야명으로 검색이 실패하면 **정확한 법령명을 추론하여 재시도**해야 한다.

```bash
# 실패
script/klaw search "행정법" --json

# 성공
script/klaw search "행정기본법" --json
```

### 교훈

> 법학 분야명은 법령명이 아니다. 검색이 기대와 다른 결과를 반환하면 법령의 공식 명칭을 추론하여 재시도하라.

---

## 11. "벌칙 조문이면 처벌 내용이 바로 나오겠지" — 「다음 각 호」구조의 함정

### 문제

"옆 집 개를 잡아먹은 알콜중독자에 대한 처벌은?"이라는 질의를 처리하면서 동물보호법 제97조를 조회했다.

```bash
script/klaw article 동물보호법 제97조 --json
```

텍스트 일부:

```
① 다음 각 호의 어느 하나에 해당하는 자는 3년 이하의 징역 또는 3천만원 이하의 벌금에 처한다.
② 다음 각 호의 어느 하나에 해당하는 자는 2년 이하의 징역 또는 2천만원 이하의 벌금에 처한다.
...
1.제10조제1항각 호의 어느 하나를 위반한 자
2.제10조제3항제2호또는같은 조제4항제3호를 위반한 자
...
```

①항은 3년 이하, ②항은 2년 이하라고 되어 있는데, "1.제10조제1항..." 이 어느 항(①②③...)에 속하는지 텍스트만으로는 파악하기 어렵다.

### 원인

law.go.kr HTML에서 벌칙 조문의 구조는 다음과 같다.

```html
<!-- 각 항 도입부 -->
<p class="pty1_p4">① 다음 각 호의 어느 하나에 해당하는 자는 3년 이하...</p>
<p class="pty1_p4">② 다음 각 호의 어느 하나에 해당하는 자는 2년 이하...</p>

<!-- 각 호 목록 — 항별 구분 없이 순서만 보장 -->
<p class="pty1_de2h">1.제10조제1항각 호의 어느 하나를 위반한 자</p>  ← ①의 1호
<p class="pty1_de2h">2.제10조제3항제2호... 위반한 자</p>             ← ①의 2호
...
<p class="pty1_de2h">1.제10조제2항... 위반한 자</p>                  ← ②의 1호
```

각 항의 `<p>` 태그와 소속 각 호의 `<p>` 태그가 **평탄한(flat) 시퀀스**로 존재한다. 파서는 이를 순서대로 이어붙이는데, 복잡한 벌칙 조문에서는 텍스트 출력만으로 항-호 귀속 관계를 파악하기 어렵다.

### 올바른 접근

1. **`text` 명령으로 전문 조회**: 전체 법령 구조 안에서 맥락을 확인한다.
2. **조호 번호 직접 참조**: `article` 결과 텍스트에서 "1.제10조제1항"처럼 참조 조문 번호를 직접 읽어 항별 귀속을 추론한다.

```bash
# 벌칙 조문의 각 항-호 연결이 불명확할 때
script/klaw text 동물보호법 --json
```

### 교훈

> 「다음 각 호」로 시작하는 벌칙 조문은 각 호 목록이 항별로 분리되지 않고 순서로만 구분된다.
> 처벌 수위와 위반 행위의 연결이 불명확하면 `text` 명령으로 법령 전문을 조회하거나,
> 각 호 내용에 포함된 참조 조문 번호로 귀속 항을 추론하라.

---

## 12. "삭제된 조문인지 title로 알 수 있겠지" — `title: ""`의 이중 의미

### 문제

형법 조문 목록을 조회했을 때, 여러 조문이 `title: ""`로 반환되었다.

```bash
script/klaw show 형법 --json | python3 -c "
import json, sys
data = json.load(sys.stdin)
for a in data['articles']:
    if a.get('title','') == '':
        print(a['article'], repr(a['title']))
"
# 제104조의2 ''
# 제241조 ''  ← 삭제 조문
# ...
```

`title: ""`를 보고 "삭제 조문이겠지"라고 가정하면 위험하다.

```bash
script/klaw show 민법 --json | python3 -c "
import json, sys
data = json.load(sys.stdin)
deleted = [a for a in data['articles'] if a.get('title','') == '']
print(len(deleted))  # 84
"
```

민법에서 `title: ""`인 조문이 84개인데, 그 중에는 정상 조문도 있다.

```json
{"article": "제50조", "title": "", "text": "법인이 분사무소를 설치한 경우에는..."}
```

### 원인

한국 법령의 조문 형식: "제1조(제목)" 형태로 괄호 안에 제목이 오는데, 일부 조문은 제목 없이 "제50조" 형태로만 존재한다. 삭제 조문도 "제241조" 형태로만 존재한다. 파서는 두 경우 모두 `title: ""`를 반환한다.

실제 삭제 조문의 `text` 필드는 `"삭제<2016. 1. 6.>"` 형태다.

```
title: "" + text: "삭제<년. 월. 일.>"  → 삭제 조문
title: "" + text: "법인이..."          → 제목 없는 유효 조문
```

### 올바른 접근

`title: ""`를 만나면 `text` 필드를 반드시 확인한다.

```python
if a['title'] == '' and a['text'].startswith('삭제'):
    print("삭제 조문 — 내용 없음")
elif a['title'] == '':
    print("제목 없는 유효 조문 — text 참조")
```

### 교훈

> `title: ""`는 삭제 조문과 무제목 유효 조문에 모두 사용된다.
> `text` 필드가 "삭제"로 시작하는지 확인해야만 삭제 여부를 판별할 수 있다.

---

## 13. "특수문자(ㆍ) 법령명은 정확히 입력해야 하겠지" — 예상 실패가 발생하지 않은 경우

### 문제 (예상)

"식품 등의 표시ㆍ광고에 관한 법률"처럼 법령명에 중점(ㆍ, U+318D)이 포함된 경우, 일반 중간점(·, U+00B7)이나 다른 형태로 검색하면 실패할 것이라 예상했다.

### 결과 (예상과 다름)

```bash
# 다음 모두 정상 반환
script/klaw search "식품 등의 표시·광고에 관한 법률" --json   # 일반 중간점
script/klaw search "식품 표시 광고 법" --json                  # 키워드만
script/klaw search "식품등의표시광고" --json                    # 붙여쓰기
```

law.go.kr 서버가 특수문자 변형에 관대하게 매칭한다. 예상 실패가 발생하지 않았다.

### 교훈

> 특수문자(ㆍ)를 포함한 법령명은 유사 문자나 변형 형태로 검색해도 서버가 매칭한다.
> 단, 이는 관측된 동작이며 서버 정책 변경 시 달라질 수 있다.

---

## 14. "본법을 조회하면 구체적 기준을 알 수 있겠지" — 위임 조항과 시행령 체계

### 문제

"청소년 출입·고용금지 업소의 구체적 기준은?"이라는 질의에 청소년 보호법 제29조를 조회했다.

```bash
script/klaw article "청소년 보호법" 제29조 --json
```

텍스트에 "대통령령으로 정하는"이 4회 등장하지만 구체적 업소 목록이 없다. 실제 목록은 시행령에 있었다.

```bash
script/klaw article "청소년 보호법 시행령" 제5조 --json
# → 단란주점, 유흥주점, 노래연습장업, 일반게임제공업 등 구체 목록 반환
```

### 원인

한국 법령의 **3단계 위임 체계**:

```
법률 (원칙·금지·권리·의무 규정)
  ↓ "대통령령으로 정한다"
시행령 (구체적 기준·절차·목록)
  ↓ "총리령/부령으로 정한다"
시행규칙 (세부 서식·기준·방법)
```

법률 조문에서 "대통령령으로 정하는", "총리령으로 정하는", "부령으로 정하는"이 등장하면 해당 내용은 반드시 하위 법령에 있다.

### 올바른 접근

```bash
# 1. 본법에서 위임 패턴 확인
script/klaw article "청소년 보호법" 제29조 --json
# → "대통령령으로 정하는" 발견

# 2. 시행령 탐색
script/klaw search "청소년 보호법 시행령" --json
script/klaw show "청소년 보호법 시행령" --json

# 3. 관련 조문 조회
script/klaw article "청소년 보호법 시행령" 제5조 --json
```

### 교훈

> 조문에 "대통령령으로 정하는", "총리령으로 정하는"이 포함되면 구체적 내용은 시행령/시행규칙에 있다.
> 법률만 조회해서는 완전한 답을 얻을 수 없다. 반드시 시행령까지 탐색하라.

---

## 15. "article 결과에 별표 수치가 포함되겠지" — 별표(別表)의 파싱 불가

### 문제

근로기준법 제80조 장해보상을 조회했다.

```bash
script/klaw article 근로기준법 제80조 --json
```

텍스트: "평균임금에 **별표에서 정한 일수**를 곱한 금액의 장해보상을 하여야 한다."

"별표에서 정한 일수"가 핵심인데, 별표 내용(장해등급별 일수 표)이 없다. `text` 명령으로도 동일하다.

```bash
script/klaw text 근로기준법 --json
# "별표"라는 단어만 있고 표 내용 없음
```

### 원인

law.go.kr에서 별표(附表)는 `#conScroll` 영역 밖에 위치하거나 별도 요청으로 제공된다.

```
#conScroll (파서가 읽는 영역)
  ├── 조문 본문 (div.pgroup)
  └── (별표는 이 영역에 없음)

별표 데이터 → 별도 DOM 또는 별도 서버 요청
```

파서가 `#conScroll`만 파싱하므로 별표에 접근하지 못한다.

### 영향

별표·서식을 참조하는 조문:
- 근로기준법 제80조 (별표 — 장해등급별 보상일수)
- 산업재해보상보험법 관련 조문
- 처벌 기준표가 별표인 경우

이런 조문에서는 핵심 수치·기준을 klaw로 확인할 수 없다.

### 교훈

> 조문 텍스트에 "별표", "서식", "[별표 N]" 참조가 있으면 해당 내용은 klaw로 조회할 수 없다.
> 사용자에게 이 한계를 명시하고, 필요하면 law.go.kr에서 직접 확인하도록 안내하라.

---

## 16. "준용 조항을 조회하면 내용을 알 수 있겠지" — 준용의 내용 추적 부담

### 문제

민법 제96조를 조회했다.

```bash
script/klaw article 민법 제96조 --json
```

결과:

```json
{
  "article": "제96조",
  "title": "준용규정",
  "text": "제58조제2항,제59조 내지 제62조,제64조,제65조및제70조의 규정은 청산인에 이를 준용한다."
}
```

"어떤 규정이 청산인에게 적용되는가?"를 알려면 제58조②, 제59조~제62조, 제64조, 제65조, 제70조를 각각 조회해야 한다. 준용 조항 자체에는 내용이 없다.

### 원인

법령의 준용(準用)은 중복 입법을 피하는 기법이다. 어떤 사항을 다른 조문의 규정에 따라 처리하도록 지시한다. klaw는 참조를 자동으로 추적하지 않는다.

준용이 연쇄되는 경우(A → B를 준용 → B → C를 준용)에는 추적 단계가 늘어난다.

### 올바른 접근

준용 조항 텍스트에서 피준용 조문 번호를 추출하여 각각 조회한다.

```bash
# 준용 조항: "제59조 내지 제62조"
script/klaw article 민법 제59조 --json
script/klaw article 민법 제60조 --json
script/klaw article 민법 제61조 --json
script/klaw article 민법 제62조 --json
```

"제N조 내지 제M조"는 N부터 M까지 모두 조회해야 한다.

### 교훈

> 준용 조항은 내용이 없고 참조만 있다. 실제 규정을 파악하려면 피준용 조문을 각각 조회하라.
> "제N조 내지 제M조"는 범위 내 전 조문을, "제N조 및 제M조"는 지정된 조문만을 의미한다.

---

## 17. "0건이면 결과가 없는 거겠지" — 사이트 개편이 숨긴 전면 장애

### 문제

2026-12-25에 확인하니 `search "근로기준법"`이 종료 코드 0과 함께 0건을 반환했다. `article`과 `show`는
"법령을 찾을 수 없습니다"로 끝났다. 존재하는 법령을 모두 없다고 답하는 상태였지만 오프라인 테스트는
전부 통과했다.

### 원인

law.go.kr 개편으로 두 곳이 동시에 깨졌다.

| 대상 | 개편 전 | 개편 후 |
|---|---|---|
| 검색 | `lsScListR.do` POST + 쿠키 | `lsSc.do` GET 응답에 결과 표 포함. 기존 주소는 HTTP 200 + `#error500` |
| 검색 범위 | `section` | `tabMenuIdx` (1, 3, 4) |
| 결과 링크 | `lsViewWideAll`, `fLsListView` | `lawInfoPop` |
| 총 건수 | `#readNumDiv strong` | `#totCnt span` |
| 시행일 | `lsPopViewAll2()` 네 번째 인자 | `#frm_efYd` |

장애가 드러나지 않은 이유는 파서의 기본값이었다. 건수 요소가 없으면 `0`, 시행일이 없으면 공포일을
사용했기 때문에 구조 변경이 정상적인 "결과 없음"으로 바뀌었다. 픽스처 테스트는 저장된 옛 HTML만
검사하므로 이를 알 수 없었다.

### 해결

- 새 검색 페이지와 시행일 필드에 맞춰 파서를 교체했다.
- 오류 페이지는 `NetworkError`, 예상한 요소가 없으면 `ParseError`로 처리했다.
- 새 응답에 있는 시행일·현행 여부를 반환하고, 이름이 같으면 현행 법령을 우선 선택하게 했다.
  개편 전 검증 기록의 근로기준법 `285279`는 2027-01-01 시행 예정 버전이었다.

### 교훈

> "없음"과 "읽지 못함"을 같은 값으로 표현하지 마라. 스크래퍼의 조용한 기본값은 장애를 오답으로 바꾼다.
> 오프라인 테스트의 통과는 사이트가 그대로라는 뜻이 아니다. 실제 조회 테스트를 함께 실행하라.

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
| 공포일/시행일 혼동 | `ancYd`를 `efYd`로 오사용 | JS 호출 4번째 인자 추출; HTTP 200도 에러일 수 있음 |
| CSS 클래스 불완전 | 조문 구조별 클래스 미파악 | pgroup 내 `<p>` 태그 클래스 전수 출력 |
| 법학 분야명 오사용 | 약칭을 법령명으로 혼동 | 정확한 법령명 추론 후 재검색 |
| 벌칙 조문 항-호 미연결 | 평탄한 HTML 시퀀스의 구조적 한계 | `text`로 전문 조회 또는 참조 조문 번호로 추론 |
| `title: ""` 이중 의미 | 삭제 조문과 무제목 유효 조문 구분 불가 | `text` 필드가 "삭제"로 시작하는지 확인 |
| 위임 조항 미탐색 | 본법에 "대통령령으로 정한다"만 있음 | 시행령/시행규칙까지 탐색 |
| 별표 미파싱 | 조문 조회에 별표 본문이 포함되지 않음 | `annex`로 별도 조회 |
| 준용 조항 내용 없음 | 참조만 있고 내용 없음 | 피준용 조문 번호를 각각 조회 |
| 구조 변경을 0건으로 처리 | 파싱 실패와 빈 결과를 구분하지 않음 | 필수 요소가 없으면 오류로 처리 + live 테스트 |
