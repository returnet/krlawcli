# FAILURES.md — Failure Log (append-only)

---

## 2026-03-17 — 테스트 질의 3건 수집 실패사례

### F-001: efYd 오사용으로 show/article이 빈 결과 반환

**증상**: 일부 법령(예: 식품 등의 표시ㆍ광고에 관한 법률)에서 `show` 명령이 `articles: []` 반환, `article` 명령이 종료코드 3으로 실패.

**근본 원인**: `parser.py`의 `fetch_law_info`에서 POST 데이터의 `efYd`를 `ancYd`(공포일)와 동일하게 사용했으나, 일부 법령은 `efYd`(시행일)가 공포일과 다름. 잘못된 `efYd`로 POST 시 서버가 HTTP 200 + `#error500` 에러 페이지 반환.

**수정**: `_extract_ef_yd()` 함수 추가 — 메타 HTML의 `lsPopViewAll2()` JS 호출 4번째 인자에서 실제 `efYd` 추출. 에러 페이지 감지(`_is_error_page`) + 재시도 로직 추가.

**파일**: `project/law/parser.py`

---

### F-002: 각 호 목록이 article 조회에서 누락

**증상**: `article` 명령 결과에 "다음 각 호의 어느 하나에 해당하는 자는..." 이후 구체 각 호 내용이 빠짐.

**근본 원인**: `_extract_article_text`의 CSS 셀렉터가 `p.pty1_p4, p.pty1_de2_1, p.pty1_de2`만 포함하고 각 호 항목에 쓰이는 `p.pty1_de2h`를 누락.

**수정**: `p.pty1_de2h`를 셀렉터에 추가.

**파일**: `project/law/parser.py`

---
