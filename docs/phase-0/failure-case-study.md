# Phase 0 실패 사례 연구

## init.sh macOS 호환성 문제

**문제**: `init.sh`의 `${LANG^}` (bash 대문자 변환) 구문이 macOS bash 3.2에서 동작하지 않음.

**원인**: macOS 기본 bash는 3.2 (GPL 변경으로 인해 업데이트 중단). `${var^}` 구문은 bash 4.0+ 기능.

**해결**: `curl`로 직접 Python.gitignore를 다운로드.

```bash
curl -sfL "https://raw.githubusercontent.com/github/gitignore/main/Python.gitignore" -o .gitignore
```

**교훈**: init.sh에 macOS 호환성 패치 필요. `${LANG^}` → `python` (하드코딩) 또는 `tr '[:lower:]' '[:upper:]'` 사용.

## GitHub remote SSH 인증 문제

**문제**: `gh repo create --push`가 SSH key 없이 실패.

**해결**: `git remote add origin https://...`로 HTTPS remote 수동 추가.
