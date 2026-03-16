# PLAN.md — krlawcli Implementation Plan

## Overview

klaw-skill은 대한민국 법령을 API 없이 law.go.kr 웹 스크래핑으로 조회하는 Agent Skill + CLI 도구다.

- **Status:** Phase 0 진행 중
- **Last updated:** 2026-03-16
- **Dependency graph:** `Phase 0 → Phase 1 → Phase 2 → Phase 3 → Phase 4`

## Agent Roles

| Agent ID | Responsibility | Phases owned |
|----------|---------------|--------------|
| agent-0 | Foundation scaffold, uv project init | Phase 0 |
| agent-1 | HTTP client, cache layer | Phase 1 |
| agent-2 | Law modules (search, resolver, parser, article) | Phase 2 |
| agent-3 | CLI commands, rich display, --json mode | Phase 3 |
| agent-4 | script/klaw entrypoint, SKILL.md, build automation | Phase 4 |

## Coding Conventions

| Convention | Rule |
|------------|------|
| Language | Python 3.12 |
| Naming | `snake_case` (files, functions, variables), `PascalCase` (classes) |
| Type hints | All public functions |
| Imports | Absolute: `from project.core.http_client import HttpClient` |
| Error handling | Custom exceptions in `project/core/exceptions.py`; exit codes at CLI boundary only |
| Exit codes | 0=success, 1=network, 2=parse, 3=not found, 4=invalid args |
| Test commands | `uv run pytest tests/ -v` |
| Lint | `uv run ruff check project/ tests/` |
| Format | `uv run ruff format project/ tests/` |
| Commits | `<type>(<scope>): <description>` + `closes T-N.M` |
