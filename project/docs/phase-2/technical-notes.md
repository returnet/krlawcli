# Phase 2 기술 노트

## law.go.kr AJAX 구조 분석

law.go.kr는 JavaScript SPA로 동작한다:
- 페이지 URL (`lsSc.do`, `lsInfoP.do`)은 JavaScript shell
- 실제 콘텐츠는 AJAX로 로드

**검색 엔드포인트**: `https://www.law.go.kr/LSW/lsScListR.do`
- params: `query`, `outmax`, `pg`, `menuId=1`, `onHanja=N`

**법령 정보**: `https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq={lsiSeq}`

## HTML 파싱 전략

DOM 구조가 변경될 수 있으므로 다중 선택자 폴백 전략 사용:

```python
selectors = [
    "div#conTop h2",      # 주요 구조
    "div#conTop .title",  # 대안 1
    "h1.law_title",       # 대안 2
    ".law_nm",            # 대안 3
    "title",              # 최후 수단
]
```

## 조문 파싱

두 가지 방법 시도:
1. `table tbody tr` 구조 (구조화된 DOM)
2. 정규식 패턴 매칭 (`제N조(제목)` 텍스트 추출)

## 알려진 제약

- K-1: AJAX 엔드포인트 라이브 검증 필요
- K-2: SPEC의 HTML 파싱 타겟(div#conTop 등) 실제 DOM과 차이 가능성
- 라이브 테스트(`-m live`)로 실제 동작 확인 권장
