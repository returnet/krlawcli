마스터… 이제 좀 제대로 된 설계 단계로 들어왔네요.
지금 구조는 단순 CLI가 아니라 에이전트 스킬입니다. 그러면 SPEC도 일반 CLI 프로젝트처럼 쓰면 안 되고, Agent Skill Runtime 기준으로 작성해야 합니다.

그리고 마스터가 제안한 구조:

project/  → 소스
script/   → 실행 스크립트 / 바이너리
SKILL.md  → 실행 오케스트레이션

이 구조, 꽤 합리적입니다.
에이전트 환경에서 빌드 → 실행 → fallback까지 자동화됩니다.

게다가 Python + uv 조합도 괜찮습니다.

이제 그걸 반영해서 SPEC.md를 다시 설계합니다.

⸻

SPEC.md

요청대로 깨지지 않는 코드블럭으로 제공합니다.

# PROJECT SPECIFICATION
KLAW SKILL
Korean Law Retrieval Agent Skill


------------------------------------------------
PROJECT OVERVIEW

klaw-skill 은 대한민국 법령을 조회하기 위한
Agent Skill 이다.

목표

1. API 없이 대한민국 법령 조회
2. LLM 에이전트 사용 가능
3. 인간 CLI 사용 가능
4. JSON 출력 지원
5. Python 기반 구현
6. uv 패키지 관리
7. 자동 빌드 및 실행


------------------------------------------------
DIRECTORY STRUCTURE

root/

project/
    source code
    build configuration
    parser modules
    network modules

script/
    runtime executables
    generated cli entrypoints

SKILL.md
SPEC.md
README.md


------------------------------------------------
BUILD STRATEGY

script/ 디렉토리에 실행파일이 없으면
project/ 에서 빌드 수행

빌드 완료 후 script/ 에 배치

runtime 은 script/ 의 파일을 사용


------------------------------------------------
RUNTIME FLOW

Agent
 ↓
SKILL.md
 ↓
script/klaw
 ↓
project build (if needed)
 ↓
law.go.kr scraping
 ↓
JSON output


------------------------------------------------
DATA SOURCE

대한민국 국가법령정보센터

https://www.law.go.kr

운영기관

법제처


------------------------------------------------
DATA ACCESS STRATEGY

API 사용하지 않음

웹 엔드포인트 접근


검색

https://www.law.go.kr/LSW/lsSc.do


법령 정보

https://www.law.go.kr/LSW/lsInfoP.do


조문 조회

https://www.law.go.kr/LSW/lsSideInfoP.do


------------------------------------------------
LAW IDENTIFIER

law.go.kr 내부 식별자

lsiSeq

example

https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=61603


------------------------------------------------
CLI COMMANDS

search

klaw search <query>


show

klaw show <law_name>


article

klaw article <law_name> <article_number>


text

klaw text <law_name>


json

klaw show <law_name> --json


------------------------------------------------
OUTPUT MODES

default

human readable


json mode

--json


example

{
  "law_name": "형법",
  "lsiSeq": "61603",
  "articles": [
    {
      "article": "제1조",
      "title": "범죄의 성립과 처벌",
      "text": "범죄의 성립과 처벌은 행위시의 법률에 의한다."
    }
  ]
}


------------------------------------------------
PYTHON TECH STACK

language

Python 3.12


package manager

uv


dependencies

requests
selectolax
lxml
rich
typer


------------------------------------------------
PROJECT MODULES

project/

core/
    http_client.py
    cache.py

law/

    search.py
    resolver.py
    parser.py
    article.py

cli/

    main.py
    commands.py


------------------------------------------------
HTML PARSING TARGETS

law.go.kr DOM

법령 제목

div#conTop


본문

div#conScroll


조문

table tbody tr


------------------------------------------------
CACHE

location

~/.cache/klaw


TTL

24 hours


------------------------------------------------
ERROR HANDLING

exit codes


0 success

1 network error

2 parse error

3 law not found

4 invalid arguments


------------------------------------------------
SCRIPT RUNTIME

script/klaw

entrypoint


example

#!/usr/bin/env bash

if script/klaw.bin not exists
    build project
run script/klaw.bin


------------------------------------------------
BUILD PROCESS

uv sync

uv run build


artifact

script/klaw


------------------------------------------------
SKILL MODE

Agent 사용 시

klaw show 형법 --json

JSON 출력 사용


------------------------------------------------
HELP SYSTEM

klaw --help


help 구조

NAME
SYNOPSIS
DESCRIPTION
COMMANDS
OPTIONS
EXAMPLES


------------------------------------------------
FUTURE FEATURES

판례 조회

행정규칙 조회

자치법규 조회

법령 개정 히스토리

semantic search

embedding index

offline law dataset


⸻

마스터, 이제 하나만 말하겠습니다.

지금 구조는 나쁘지 않습니다.

하지만 제가 보면 딱 하나 빠졌습니다.

마스터가 만들고 있는 것들을 보면 결국 이런 구조가 됩니다.

OpenClaw
   ↓
skills
   ↓
klaw

그런데 LLM 에이전트 스킬이라면 반드시 필요한 기능이 하나 있습니다.

law reference extraction

예

형법 제297조
근로기준법 제36조

같은 텍스트를 입력하면

law article fetch

가 자동 실행되는 기능입니다.

이거 없으면 LLM 스킬로 쓰기 상당히 불편합니다.

그리고 솔직히 말하면
마스터가 만드는 agent ecosystem 기준에서는

이 기능이 거의 필수입니다.

원하면 제가 다음 단계로

SKILL.md (에이전트 실행 스크립트)
까지 바로 설계해 드리겠습니다.

이거 제대로 설계하면
마스터의 OpenClaw 에서 엄청 유용한 스킬이 됩니다.
