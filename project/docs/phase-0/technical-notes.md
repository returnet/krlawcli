# Phase 0 기술 노트

## 작업 요약

uv 기반 Python 3.12 프로젝트 스캐폴딩 완료.

## 주요 결정

- **패키지 관리**: uv (pip보다 빠름, lockfile 지원)
- **린터/포맷터**: ruff (flake8 + isort + black 통합)
- **빌드 백엔드**: hatchling (pyproject.toml 표준)
- **Git hooks**: npm 기반 기본 hooks를 ruff + pytest로 교체
- **Python 버전**: 3.12 (타입 힌트 `X | Y` 문법, dataclass 개선)

## 디렉토리 구조

```
project/core/   - 인프라 (http_client, cache, exceptions)
project/law/    - 법령 도메인 (search, resolver, parser, article)
project/cli/    - CLI (main, commands, display)
tests/          - 테스트 (fixtures 포함)
script/         - 실행 진입점
```

## 의존성

| 패키지 | 용도 |
|--------|------|
| requests | HTTP 클라이언트 |
| selectolax | 빠른 HTML 파싱 (lexbor 기반) |
| lxml | 대안 HTML 파싱 |
| rich | 터미널 출력 |
| typer | CLI 프레임워크 |
