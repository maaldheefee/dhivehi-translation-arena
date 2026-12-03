---
id: TASK-6
title: Show query difficulty distribution on the stats dashboard
status: Done
assignee:
  - '@dev'
created_date: '2026-12-03T15:03:00Z'
updated_date: '2026-12-03T15:09:00Z'
labels:
  - ready-for-agent
dependencies: []
references:
  - docs/elo-improvement-plan.md
  - app/services/stats_service.py
priority: medium
type: enhancement
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Query difficulty tiers (easy/medium/hard/unknown) drive the Evaluation Session query policy and the 3-star tie rule, but /stats never shows them. get_query_difficulty() in app/services/stats_service.py classifies every query, yet the result is only visible indirectly through selection behavior. Surface the distribution so a misclassified or all-unknown query pool is visible to the user.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 calculate_query_difficulty_distribution() in app/services/stats_service.py returns per-tier counts and queries for the predefined query pool; every predefined query appears in exactly one tier, and a query missing from the difficulty map defaults to unknown
- [x] #2 The /stats route passes the breakdown to stats.html, and the page renders a Query Difficulty section with per-tier counts and a collapsible per-query table
- [x] #3 Tests cover tier counts, exclusion of non-predefined queries, the missing-map-entry default, and the stats route contract; uv run pytest passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Add calculate_query_difficulty_distribution() to stats_service: call get_query_difficulty(), join against PREDEFINED_QUERIES, return ordered tier groups with counts, defaulting missing ids to unknown.
2. Pass the breakdown from app/blueprints/stats.py to the template.
3. Render a Query Difficulty section in templates/stats.html (tier stat cards + collapsible query table); add tier badge CSS and en/dv i18n keys.
4. Add tests: service counts/exclusions/defaults, stats route context, UI contract assertions.
5. Update CHANGELOG Unreleased/Added and tick the Phase 4 checklist item in docs/elo-improvement-plan.md.
6. Run uv run pytest and uv run ruff check.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented calculate_query_difficulty_distribution() in app/services/stats_service.py. It reuses the cached get_query_difficulty() map, filters Query rows to PREDEFINED_QUERIES, orders by query id, and returns total plus ordered tier groups (easy, medium, hard, unknown) with counts and {query_id, source_text}. Map misses and unexpected tier strings fall into unknown so no stored query disappears from the totals.

/stats now passes query_difficulty to templates/stats.html, which renders four count cards and a collapsed table listing every stored predefined query with its tier badge. Added tier badge CSS, en+dv i18n keys, a CHANGELOG entry, and ticked the Phase 4 checklist item in docs/elo-improvement-plan.md.

Verification:
- uv run pytest -q -> 112 passed, 2 warnings (106 baseline + 6 new).
- uv run ruff check on changed files -> All checks passed. uv run ruff format --check -> 5 files already formatted.
- End-to-end render script against a seeded SQLite DB: classifier returned easy/hard/medium/unknown exactly as seeded; distribution [('easy',1),('medium',1),('hard',1),('unknown',1)], total 4; GET /stats/ returned 200 with the section, all four badges and Dhivehi labels, every predefined query listed, and the ad-hoc query excluded.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added a Query Difficulty section to /stats. calculate_query_difficulty_distribution() summarizes the cached classifier output for the stored predefined query pool as per-tier counts plus per-query entries, defaulting missing or unexpected tiers to unknown. The dashboard shows four tier cards and a collapsible table; ad-hoc user text stays out of the pool.

Verified: uv run pytest -q -> 112 passed; ruff check/format clean on changed files; seeded SQLite render of /stats/ returned 200 and showed the expected 1 easy / 1 medium / 1 hard / 1 unknown split with all queries listed and the ad-hoc query excluded.

Risk: none to data or schema (read-only queries). The section lists only predefined queries that already exist in the database, so untouched predefined queries are absent until first use.
<!-- SECTION:FINAL_SUMMARY:END -->
