# CLAUDE.md — krlawcli

This file is loaded automatically by Claude Code at session start.

## Harness Protocol Reference

Harness guide: `~/.claude/harness-guide.md`

### Coordination files (read + update every session)
- `PLAN.md` — authoritative phase/task spec
- `TASKS.md` — live execution queue (todo/doing/done/blocked/skip)
- `STATE.md` — current phase, worktrees, next action, session log
- `AGENTS.md` — agent registry, ownership, status
- `FAILURES.md` — append-only failure log
- `DOCS.md` — decision/finding log

### Core rules (§4 summary)
- Read STATE.md at every session start; update at session end
- TASKS.md: todo→doing when first file written; doing→done after validation
- Coordination file commits are `chore` type, at session end, never mixed with feature commits
- Every new branch pushed immediately: `git push -u origin <branch>`

### Documentation (§8.2 — MANDATORY)
- Before any phase PR: create `docs/phase-N/failure-case-study.md` AND `docs/phase-N/technical-notes.md`
- Language: Korean
- Phase close is BLOCKED if these files do not exist
