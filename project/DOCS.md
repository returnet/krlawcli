# DOCS.md — Decision & Finding Log

## 2026-12-25 — 사이트 개편 대응

아래 2026-03-16 기록과 `docs/`의 `lsScListR.do`·PCID 쿠키·`lsPopViewAll2()` 설명은 개편 전 구조다.
- 검색: `GET /LSW/lsSc.do`가 결과 표를 HTML에 직접 포함한다. 쿠키나 AJAX 호출이 필요 없다.
- 검색 범위: `tabMenuIdx`가 결정한다(1 법령명, 3 조문내용, 4 조문제목). `tabMenuId`나 `section`만 바꾸면 법령명 검색이 된다.
- 건수: `#totCnt span`. 없으면 구조 변경으로 보고 ParseError를 낸다.
- 버전: `lawInfoPop(lsiSeq, 공포일, 공포번호, 시행일, 현행 Y/N, ...)`. 같은 lsiSeq가 시행일별로 여러 번 나올 수 있다.
- 본문: `POST /LSW/lsInfoR.do`는 유지됐다. 시행일은 `lsInfoP.do`의 `#frm_efYd`에서 얻으며, 틀리면 "기본정보 조회 실패" 스크립트만 온다.

## 2026-03-16 — AJAX 엔드포인트 발견

law.go.kr는 AJAX 기반으로 동작한다.
- 검색: `https://www.law.go.kr/LSW/lsScListR.do` (GET, params: query, outmax, pg)
- 법령정보: `https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq={lsiSeq}`
- 조문: AJAX로 본문 로드

SPEC의 페이지 URL(`lsInfoP.do`, `lsSc.do`)은 JavaScript shell이므로 직접 파싱 불가.
