# Phase 3 기술 노트

## CLI 설계

- **Typer**: 데코레이터 기반 CLI, `Annotated` 타입 힌트로 인수 정의
- **Rich**: 터미널 출력 (Table, Panel 사용)
- **display.py**: 출력 관심사 분리 (human vs JSON)

## 에러 처리 전략

예외는 도메인 레이어에서 발생, CLI 경계에서 exit code로 변환:

```
KlawError → exit 1
NetworkError → exit 1
ParseError → exit 2
LawNotFoundError → exit 3
InvalidArgsError → exit 4
```

## --json 플래그

모든 명령에 `--json` 플래그 지원:
- `ensure_ascii=False`: 한국어 그대로 출력
- `indent=2`: 가독성

## 테스트

- `typer.testing.CliRunner` 사용
- 모든 법령 모듈 mock 처리 (네트워크 불필요)
