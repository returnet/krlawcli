# krlawcli 개발 자료

설치·실행은 [루트 README](../README.md), 개발과 테스트는 [기여 안내](../CONTRIBUTING.md)를 참조한다.
이 디렉터리는 Python 구현이며, 스킬을 설치할 때에는 상위 폴더 전체가 필요하다.

## 구조

- `cli/`: 명령과 출력
- `core/`: HTTP·캐시·오류 처리
- `law/`: 법령 검색·해석·조문·별표
- `tests/`: 오프라인 및 실제 조회 검사

## 검증 기록

- [2026-12-25 사이트 개편 후 실제 조회 검증](docs/law-lookup-validation-2026-12-25.md): 14개 법령, CLI 30건의 실행 결과.
- [2026-10-21 다양한 법령 실제 조회 검증](docs/law-lookup-validation-2026-10-21.md): 13개 법령, CLI 28건의 실행 결과와 재현 방법.

## 기존 개발 기록

[설계](SPEC.md), [계획](PLAN.md), [작업 기록](TASKS.md), [상태 기록](STATE.md),
[실패 사례](docs/failure-case-study.md), [기술 해설](docs/technical-deep-dive.md)은 개발 당시의 기록이다.
명령·기능·제약의 현재 기준은 [SKILL.md](../SKILL.md)와 실행 코드이며,
기록에 나오는 과거 테스트 수나 별표 미지원 설명을 현재 사양으로 사용하지 않는다.

## 라이선스

이 디렉터리와 문서는 [MIT License](../LICENSE)를 따른다.
