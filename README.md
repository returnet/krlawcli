# krlawcli

대한민국 법령·조문·별표를 [국가법령정보센터](https://www.law.go.kr/)에서 검색하고 원문을 조회하는 Agent Skill과 Python CLI다. API 키 없이 웹 검색·상세 페이지를 읽고, 에이전트가 사용할 수 있는 JSON으로 반환한다.

[설치](#설치) · [사용법](#사용법) · [기여 안내](CONTRIBUTING.md) · [변경 기록](CHANGELOG.md) · [MIT 라이선스](LICENSE)

## 대상 환경

[Agent Skills 형식](https://agentskills.io/specification)의 `SKILL.md`를 읽고 로컬 명령을 실행할 수 있는 에이전트를 대상으로 한다. 공통 설치 위치는 사용자 범위의 `~/.agents/skills/` 또는 프로젝트 범위의 `.agents/skills/`다. 이 경로는 여러 도구가 지원하는 공통 탐색 위치이며, 모든 제품의 모든 모드에서 자동 탐색되는 것은 아니다.

- **Codex**: 사용자·저장소의 `.agents/skills/` 탐색을 지원한다. [공식 안내](https://learn.chatgpt.com/docs/build-skills)
- **Gemini CLI**: 사용자·워크스페이스에서 공통 경로를 지원한다. [공식 안내](https://geminicli.com/docs/cli/skills/)
- **pi**: 사용자·신뢰한 프로젝트에서 공통 경로를 지원한다. [공식 안내](https://github.com/badlogic/pi-mono/blob/main/packages/coding-agent/docs/skills.md)
- **ChatGPT의 스킬 실행 환경 및 기타 에이전트**: 파일 접근, 스킬 발견 방식, 셸 실행 권한을 확인한다. 일반 채팅에 파일을 첨부하는 것만으로 로컬 CLI가 설치되거나 실행되지는 않는다.

`agents/openai.yaml`은 선택적인 UI 메타데이터다. 공통 사용에 필요한 지침은 `SKILL.md`에 있다. 경로·재탐색 방법은 사용 중인 에이전트 버전의 문서를 따른다.

## 요구사항

- Python 3.12 이상 및 [uv](https://docs.astral.sh/uv/getting-started/installation/)
- macOS 또는 Linux의 Bash 실행 환경
- 의존성 설치를 위한 네트워크와 조회 시 `www.law.go.kr` HTTPS 접근
- 선택 사항: `pdftotext`가 있으면 별표 PDF 추출에 사용하며, 없으면 `pypdf`를 사용한다.

공통 권장 환경은 Python 3.12와 Bash다. macOS에서 CLI를 검증했으며, 각 에이전트의 자동 활성화까지 모두 실측한 것은 아니다.

## 설치

GitHub에서 ZIP을 내려받아 압축을 풀거나 저장소를 clone한다. 두 스킬이 한 저장소에 있으면 원하는 스킬 폴더를 선택한다. **`SKILL.md`, `script/`, `project/`가 들어 있는 폴더 전체**를 설치해야 한다.

설치 후 구조:

```text
~/.agents/skills/
└── krlawcli/
    ├── SKILL.md
    ├── README.md
    ├── LICENSE
    ├── agents/openai.yaml
    ├── script/klaw
    └── project/
        ├── pyproject.toml
        ├── uv.lock
        ├── cli/
        ├── core/
        └── law/
```

### 사용자 범위 설치

아래 명령은 다운로드한 **krlawcli 폴더 안에서** 실행한다. `rsync`가 필요하다. 기존 설치가 있으면 복사를 중단하므로, 수정 내용을 백업·비교한 뒤 업데이트한다.

```bash
test -f SKILL.md && test -f script/klaw &&
test ! -e "$HOME/.agents/skills/krlawcli" &&
test ! -L "$HOME/.agents/skills/krlawcli" &&
mkdir -p "$HOME/.agents/skills/krlawcli" &&
rsync -a --exclude='.git' --exclude='.venv' --exclude='__pycache__' \
  --exclude='.pytest_cache' --exclude='.DS_Store' \
  ./ "$HOME/.agents/skills/krlawcli/"
```

`rsync` 없이 설치할 때에는 새로 내려받은 깨끗한 krlawcli 폴더를 파일 관리자로 `~/.agents/skills/` 아래에 복사한다. 로컬 개발용 가상환경과 캐시는 복사하지 않는다.

### 프로젝트 범위 설치

대상 프로젝트의 `.agents/skills/krlawcli/`에 같은 폴더 전체를 복사한다. 대상 프로젝트에서 에이전트를 시작하고 해당 프로젝트를 신뢰하도록 설정한다. 사용자 범위와 프로젝트 범위에 같은 스킬을 중복 설치하면 도구마다 우선순위가 다를 수 있으므로 한 범위를 선택한다.

### 설치 확인

```bash
cd "$HOME/.agents/skills/krlawcli"
bash script/klaw --help
```

첫 실행은 `project/.venv/`에 의존성을 준비하므로 시간이 걸릴 수 있다. 작업 중인 에이전트에서 스킬 목록을 새로고침하거나 세션을 다시 시작한다. 인식되지 않으면 `SKILL.md`의 위치와 폴더 이름, 스킬 활성화 설정을 확인한다.

에이전트에 다음처럼 요청할 수 있다.

> krlawcli 스킬을 사용해 근로기준법의 연장·야간 근로 관련 조문을 조회하고 원문 링크와 함께 설명해 줘.

## 사용법

아래 명령은 스킬 폴더 안에서 실행한다.

```bash
bash script/klaw search "근로기준법" --json
bash script/klaw show "근로기준법" --json
bash script/klaw article "근로기준법" 제56조 --json
bash script/klaw text "근로기준법" --json
bash script/klaw annex "근로기준법" --json
bash script/klaw annex "근로기준법" "신체장해등급" --json
```

| 명령 | 기능 |
|---|---|
| `search <검색어>` | 법령명·조문 본문·조문 제목 검색 |
| `show <법령명>` | 법령명, 식별자, 조문 목록과 본문 |
| `article <법령명> <조문번호>` | 특정 조문의 번호·제목·본문 |
| `text <법령명>` | 법령 전문 텍스트 |
| `annex <법령명> [번호·제목·seq]` | 별표 목록 또는 상세 본문·원문 링크 |

검색 범위는 `-s name`(기본), `-s body`, `-s title`이다. 다른 값과 빈 검색어는 거부한다. 조문 번호는
`제56조`, `56조`, `56`을 지원하며 가지조문은 `제2조의2`, `2조의2`, `2의2`를 지원한다. 공백은 무시하며 잘못된 번호는 거부한다.

| 옵션 | 설명 |
|---|---|
| `--json` | 구조화된 JSON 출력. 에이전트 사용 시 권장 |
| `--no-cache` | 캐시를 무시하고 원문 재조회 |
| `--max N` | 검색 페이지의 최대 결과 수. 1 이상, 기본 20, 서버 요청 상한 100 |
| `--page N` | 검색 페이지 번호. 1부터 시작 |
| `--section / -s` | 검색 범위 지정 |

검색 결과에는 시행일 `effective_date`와 현행 여부 `is_current`가 포함된다. 이름이 같으면 현행 법령을 시행 예정 법령보다 우선 조회한다.
검색 결과 식별자는 `lsi_seq`, `show`·`text`의 법령 식별자는 `lsiSeq`다. `article` 결과는 `article`, `title`, `text`를 포함한다.
전체 필드와 조회 흐름은 [SKILL.md](SKILL.md)를 참조한다.

## 데이터와 한계

- 이름이 정확히 일치하지 않으면 포함 일치 또는 첫 검색 결과를 선택한다. 모호한 이름은 먼저 검색하고 반환 법령명을 확인한다.
- 시행일·연혁을 지정하는 옵션은 없다. 특정 시점의 적용 법령은 원문에서 확인한다.
- 별표의 텍스트를 추출해도 표의 행·열·항목 관계가 보존된다고 보장하지 않는다. 수치와 연결 관계는 원문 PDF 등과 대조한다.
- 조문 제목이 비어 있다는 사실만으로 삭제 조문이라고 판단하지 않는다.
- 원문 사이트 구조 변경·비실명화·검색 누락 때문에 빈 결과나 추출 누락이 생길 수 있다.
- 기본 캐시는 `~/.cache/klaw/`에 24시간 저장된다. `--no-cache`는 재조회 옵션이다.
- 검색어와 조회 식별자는 국가법령정보센터에 전송된다. 이 CLI 코드에는 별도 분석용 텔레메트리 전송 기능이 없다.
- 코드의 MIT 라이선스는 조회한 외부 자료의 이용 조건까지 변경하지 않는다.
- 조회 결과와 에이전트의 설명은 법률 자문을 대체하지 않는다.

## 문제 해결

| 상황 | 확인 사항 |
|---|---|
| `uv`를 찾을 수 없음 | uv 설치 후 PATH가 적용된 터미널에서 재실행 |
| 스킬은 보이지만 실행 불가 | Bash·Python·네트워크·스킬 폴더 쓰기 권한 확인 |
| 빈 출력 | 실행 완료와 종료 코드를 먼저 확인. 진행 중 세션이면 완료까지 대기 |
| 오래된 결과 의심 | `--no-cache`로 한 번 재조회 |
| 결과 없음 | 검색어·검색 범위를 바꾸고 공식 원문에서도 확인 |
| JSON 파싱 실패 | stdout과 stderr 분리. 오류 메시지는 JSON이 아닐 수 있음 |

종료 코드: `0` 성공, `1` 네트워크/기타 오류, `2` 파싱 또는 CLI 사용법 오류,
`3` 대상 없음, `4` 애플리케이션 인수 검증 실패. 세부 대응은 [SKILL.md](SKILL.md)에 있다.

## 개발과 기여

설치된 스킬을 직접 수정하기보다 별도 checkout에서 작업한다. 환경 구성·오프라인/온라인 테스트·이슈 작성 기준은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참조한다.
사이트 개편 후 14개 법령·30건의 조회 결과는 [2026-12-25 검증 기록](project/docs/law-lookup-validation-2026-12-25.md)에,
재현 방법은 [2026-10-21 검증 기록](project/docs/law-lookup-validation-2026-10-21.md#재실행)에 정리했다.
기존 설계·개발 기록은 [project/README.md](project/README.md)에서 안내한다.

## 라이선스

코드와 이 저장소의 문서는 [MIT License](LICENSE)를 따른다.
