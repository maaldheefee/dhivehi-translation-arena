---
id: TASK-8
title: Remove duplicated stats and rating code flagged by habit-hooks
status: Done
assignee: []
created_date: '2026-12-10T15:12:00Z'
updated_date: '2026-12-24T15:05:00Z'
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
- [x] #1 The SQLite word-count expression and the translation cost/appearance aggregate query move into one named helper in stats_service.py; calculate_model_scores() and calculate_base_model_groups() call it and keep their current output
- [x] #2 The duplicated rating-state block in elo_service.py:534-545 and vote_service.py:208-219 is unified behind one named concept, or the divergence is documented and pinned by a test
- [x] #3 uv run pytest passes and uv run ruff check/format is clean on the touched files
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Extract the per-model translation aggregate query in stats_service.py into _model_translation_aggregates(session) and call it from calculate_model_scores() and get_cost_breakdown().
2. Extract the star-rating pair to comparison outcome mapping in vote_service.py into _rating_pair_outcome() and call it from _derive_pairwise_from_votes() and ELOService.derive_from_existing_votes() (which passes no difficulty, so it keeps the default unknown).
3. Add tests for _rating_pair_outcome and for get_cost_breakdown word-count aggregation.
4. Run uv run pytest and uv run ruff check/format on the touched files.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Refactor done in app/services/stats_service.py, app/services/vote_service.py, app/services/elo_service.py.

- _model_translation_aggregates(session) now owns the SQLite word-count expression and the per-model count/cost/source_word_count aggregate query. Both calculate_model_scores() and get_cost_breakdown() call it and read the shared label 'generations'.
- _rating_pair_outcome(r1, r2, model1, model2, query_difficulty='unknown') now owns the skip test plus the winner/loser/score mapping. _derive_pairwise_from_votes() passes query_difficulty; ELOService.derive_from_existing_votes() passes nothing and keeps the previous 'unknown' default. It returns None when the pair is skipped.
- Added 5 tests in tests/test_glicko2.py (TestRatingPairOutcome) and 1 in tests/test_stats_service.py (get_cost_breakdown cost, count, word count, projected cost).
- uv run ruff format also reflowed one pre-existing long line in stats_service.get_query_difficulty (line 458 on main) so the touched file passes uv run ruff format --check.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Removed all 6 duplicated blocks that habit-hooks reported.

- stats_service.py: the SQLite word-count expression and the per-model translation aggregate query moved into _model_translation_aggregates(session). calculate_model_scores() and get_cost_breakdown() both call it; the shared count label is 'generations'.
- vote_service.py: _rating_pair_outcome() owns the star-rating pair outcome (skip check, winner, loser, score). _derive_pairwise_from_votes() and ELOService.derive_from_existing_votes() both call it. The ELO path keeps the 'unknown' difficulty default it had before.
- Tests: 5 cases for _rating_pair_outcome and 1 for get_cost_breakdown aggregation.

Verification: uv run pytest -> 127 passed, 2 warnings. uv run ruff check and uv run ruff format --check on the 5 touched files -> clean. habit-hooks --branch -> passed.
<!-- SECTION:FINAL_SUMMARY:END -->
