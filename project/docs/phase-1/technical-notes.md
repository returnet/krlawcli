# Phase 1 기술 노트

## HTTP 클라이언트 설계

- `requests.Session` + `HTTPAdapter` + `urllib3.Retry`로 연결 풀링 및 재시도
- Browser-like User-Agent로 차단 방지
- `Accept-Language: ko-KR` 헤더로 한국어 응답 유도
- 재시도: 3회, 1s/2s/4s 대기 (지수 백오프)
- 상태 코드 429/5xx에 대해 자동 재시도

## 캐시 설계

- `~/.cache/klaw/` 디렉토리
- URL + params의 SHA256 해시를 파일명으로 사용
- `.meta` JSON sidecar 파일로 타임스탬프 관리
- TTL: 기본 24시간 (생성자 파라미터로 조정 가능)
- 캐시 무효화: TTL 초과 시 파일 삭제 후 None 반환

## rate limiting 고려

law.go.kr 과도한 요청 시 차단 가능. 현재 구현:
- 재시도 시 지수 백오프 적용
- 429 응답 시 자동 대기
- `--no-cache` 플래그로 캐시 우회 가능
