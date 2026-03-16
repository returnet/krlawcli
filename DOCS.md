# DOCS.md — Decision & Finding Log

## 2026-03-16 — AJAX 엔드포인트 발견

law.go.kr는 AJAX 기반으로 동작한다.
- 검색: `https://www.law.go.kr/LSW/lsScListR.do` (GET, params: query, outmax, pg)
- 법령정보: `https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq={lsiSeq}`
- 조문: AJAX로 본문 로드

SPEC의 페이지 URL(`lsInfoP.do`, `lsSc.do`)은 JavaScript shell이므로 직접 파싱 불가.
