# 기여 안내

버그 수정, 원문 파싱 개선, 검색 품질 확인, 한국어 문서 개선을 환영한다.

## 개발 환경

아래 명령은 `SKILL.md`가 있는 스킬 루트에서 실행한다.

```bash
uv sync --project project --python 3.12 --group dev --frozen
PYTHONPATH="$PWD" uv run --project project --no-sync python -m pytest project/tests -m "not live" -q
```

`uv sync`는 스킬 루트를 editable import 경로로 등록한다. 위의 `PYTHONPATH` 지정은 소스 경로를 명시하기 위한 것이다. 설치형 `klaw`와 런처의 `python -m project.cli.main`은 같은 오류 처리와 종료 코드를 사용한다.

## 테스트

- 기본 테스트는 네트워크 없이 파서·모델·CLI 등의 동작을 확인한다.
- 실제 조회 검사는 사이트 상태와 검색 데이터에 따라 결과가 달라질 수 있다. 데이터 양을 제한하고 순서대로 실행한다.
- 파서 수정에는 공개 원문에서 필요한 최소 HTML을 추출한 회귀 사례를 추가한다. 새 테스트가 기존 문제를 재현하는지 확인한다.
- JSON 필드명, 종료 코드, 캐시 동작을 바꿀 때에는 사용법과 [CHANGELOG.md](CHANGELOG.md)를 함께 갱신한다.

분야별 법률·시행령·시행규칙을 조회한 추가 점검은
[2026-10-21 실제 조회 검증 기록](project/docs/law-lookup-validation-2026-10-21.md)에 정리했다.
28건의 명령, 통과 기준, 관측 수치, 재실행 방법과 검증 한계를 포함한다.
사이트 개편 후 결과는 [2026-12-25 기록](project/docs/law-lookup-validation-2026-12-25.md)에 있다.

오프라인 테스트는 저장된 HTML만 검사하므로 사이트 개편을 감지하지 못한다. 릴리스 전에는 live 테스트를 실행한다.
전체 live 테스트는 다음과 같다.

```bash
PYTHONPATH="$PWD" uv run --project project --no-sync python -m pytest project/tests -m live -q
```

작은 변경은 아래 한 건의 실제 조회부터 확인할 수 있다.

```bash
bash script/klaw search "근로기준법" --json --no-cache
```

패키징을 바꿀 때에는 `uv build --project project --wheel`로 wheel을 만들고,
저장소 밖의 새 가상환경에 설치해 `klaw --help`와 잘못된 인수의 종료 코드 4를 확인한다.
이때 `PYTHONPATH`를 해제해 checkout이 누락된 패키지를 가리지 않도록 한다.

## 이슈와 Pull Request

버그 이슈에는 실행 명령, 기대 결과, 실제 결과, 종료 코드, OS·Python·uv 버전, 공식 원문 링크를 적는다. 개인정보나 인증정보는 제거한다. 사실관계에 대한 법률 상담과 소프트웨어 오류는 구분한다.

PR에는 문제와 변경 후 동작, 실행한 검사, 남아 있는 한계를 적는다. 문서만 고쳤다면 링크·경로·명령어 확인 결과를 기록한다. 테스트를 실행하지 않았다면 그 이유를 밝히고 통과한 것처럼 표시하지 않는다.

취약점에 비밀정보가 포함돼 있으면 공개 이슈에 올리지 않는다. 저장소에 비공개 취약점 신고 기능이 활성화되어 있으면 해당 기능을 사용하고, 없으면 비밀정보를 제외한 연락 요청으로 시작한다.

## 배포 시 폴더 구조

각 스킬은 자기 폴더 안에서 독립적으로 설치할 수 있어야 한다. `SKILL.md`, `script/`, `project/`, `agents/`, 문서와 라이선스를 함께 유지한다. `project/uv.lock`은 포함하고 `.venv/`, `__pycache__/`, 테스트 캐시, 로컬 조회 결과, 인증정보는 제외한다.

두 스킬 폴더를 한 저장소에 넣어도 각 README의 내부 링크는 작동한다. 다만 GitHub는 저장소 루트의 `.github/`를 인식하므로, 하위 스킬 폴더의 이슈·PR 템플릿을 사용할 때에는 저장소 루트로 통합한다.

기여한 코드와 문서는 [MIT License](LICENSE)로 배포된다.
