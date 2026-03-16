# Phase 2 실패 사례 연구

## law.go.kr AJAX 의존성

**문제**: SPEC의 HTML 파싱 타겟(`div#conTop`, `table tbody tr`)이 실제 동작하는 DOM과 다를 수 있음.

**원인**: law.go.kr는 JavaScript로 콘텐츠를 동적으로 로드하므로, requests로 가져온 HTML에는 실제 조문이 없을 수 있음.

**현재 대응**:
1. 다중 CSS 선택자 폴백
2. 텍스트 기반 정규식 파싱 (대안)
3. `lsScListR.do` AJAX 엔드포인트 직접 타겟

**라이브 검증 필요**: `pytest -m live`로 실제 DOM 구조 확인 후 파서 조정 가능.
