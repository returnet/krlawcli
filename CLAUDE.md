# CLAUDE.md — krlawcli

This file is loaded automatically by Claude Code at session start.

## Harness Protocol Reference

Harness guide: `~/.claude/harness-guide.md`

### Coordination files (read + update every session)
- `project/PLAN.md` — authoritative phase/task spec
- `project/TASKS.md` — live execution queue (todo/doing/done/blocked/skip)
- `project/STATE.md` — current phase, worktrees, next action, session log
- `project/AGENTS.md` — agent registry, ownership, status
- `project/FAILURES.md` — append-only failure log
- `project/DOCS.md` — decision/finding log

### Core rules (§4 summary)
- Read project/STATE.md at every session start; update at session end
- project/TASKS.md: todo→doing when first file written; doing→done after validation
- Coordination file commits are `chore` type, at session end, never mixed with feature commits
- Every new branch pushed immediately: `git push -u origin <branch>`

### Documentation (§8.2 — MANDATORY)
- Before any phase PR: create `project/docs/phase-N/failure-case-study.md` AND `project/docs/phase-N/technical-notes.md`
- Language: Korean
- Phase close is BLOCKED if these files do not exist
