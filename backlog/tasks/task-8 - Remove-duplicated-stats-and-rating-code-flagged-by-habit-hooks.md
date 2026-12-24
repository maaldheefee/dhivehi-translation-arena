---
id: TASK-8
title: Remove duplicated stats and rating code flagged by habit-hooks
status: To Do
assignee: []
created_date: '2026-12-10T15:12:00Z'
labels:
  - ready-for-agent
dependencies: []
references:
  - docs/elo-improvement-plan.md
priority: low
type: chore
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
habit-hooks --branch on auto/TASK-7 reported 6 duplicated blocks, all pre-existing (none introduced by TASK-7):
- app/services/stats_service.py:40-47 and 47-60 vs 595-602 and 602-615 — the SQLite word-count expression and the translation cost/appearance aggregate query are copy-pasted between calculate_model_scores() and calculate_base_model_groups().
- app/services/elo_service.py:534-545 vs app/services/vote_service.py:208-219 — the same rating state block appears in both services.

Fix direction: name the concept. The stats_service pair is one 'translation aggregates with word count' query; give it a helper and let both functions call it. For the elo/vote pair, either unify the block behind one named concept or record why the two copies must diverge (pinned by a test).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The SQLite word-count expression and the translation cost/appearance aggregate query move into one named helper in stats_service.py; calculate_model_scores() and calculate_base_model_groups() call it and keep their current output
- [ ] #2 The duplicated rating-state block in elo_service.py:534-545 and vote_service.py:208-219 is unified behind one named concept, or the divergence is documented and pinned by a test
- [ ] #3 uv run pytest passes and uv run ruff check/format is clean on the touched files
<!-- AC:END -->
