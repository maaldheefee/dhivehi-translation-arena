# Ranking Methodology: Design Rationale and Technical Analysis

## Executive Summary

The Dhivehi Translation Arena is a **single-user, low-volume personal benchmark** used in sporadic bursts when new models are released. The methodology separates two complementary signals rather than blending them:

1. **Relative Ranking (Canonical): Glicko-2** — tracks rating ($\mu$), uncertainty ($\text{RD}$), and volatility ($\sigma$) from pairwise comparisons, ordering models conservatively by `elo_rating - 2 * effective_RD`.
2. **Absolute Quality Profile (Independent): 4-Point Star Ratings** — captures standalone translation usability (`3★`, `2★`, `1★`, `-1 Trash`) using a non-linear `[+3, +1, 0, -2]` point scale.

---

## 1. System Overview

```mermaid
flowchart TD
    subgraph UserInput["User Input Layer"]
        A[User Views Translation] --> B{Evaluation Mode}
        B -->|"Rating Ballot"| C[Star Rating: 3, 2, 1, or -1 Trash]
        B -->|"Quick Compare"| D[Explicit Pairwise A vs B]
    end

    subgraph Storage["Immutable Raw Evidence"]
        C --> E[(rating_ballots & votes)]
        D --> F[(pairwise_comparisons: explicit, weight=1.0)]
        E --> G[(pairwise_comparisons: derived, weight=1/k-1)]
    end

    subgraph Projection["Deterministic Projection Layer"]
        F --> H[Glicko-2 Simultaneous Period Update]
        G -->|"Skipped if explicit exists for same pair"| H
        H --> I[Conservative Rating: ELO - 2 * effective_RD]
        E --> J[Absolute Star Profile & Avg Score]
    end

    subgraph Output["Output Layer"]
        I --> K[Canonical Leaderboard]
        J --> K
        I --> L[Bang for Buck Metric]
    end
```

---

## 2. Rating Scale Design (Absolute Quality)

### 2.1 The 4-Point Ordinal Scale

| Rating | Label | User Intent | Score Contribution |
|:------:|:------|:------------|:------------------:|
| **3★** | Excellent | "Ship it. No editing needed." | **+3** |
| **2★** | Good | "Meaning correct, needs polish." | **+1** |
| **1★** | Okay | "Errors present, but understandable." | **0** |
| **-1** | Trash | "Wrong meaning, gibberish, or off-topic." | **-2** |

### 2.2 Non-Linear Point Mapping

The `[+3, +1, 0, -2]` mapping rewards consistency over high variance:

- **4 × Good (`2★`)**: `4 × 1 = +4` (reliable, predictable)
- **2 × Excellent (`3★`) + 2 × Trash (`-1`)**: `(2 × 3) + (2 × -2) = +2` (high variance, risky)

Raw integer ratings (`-1, 1, 2, 3`) are stored in `votes`, while point mappings are applied in `app/services/stats_service.py`.

---

## 3. Canonical Relative Ranking: Glicko-2

### 3.1 Parameters (Tuned for Single-User Bursts)

Defined in `app/config.py`:

| Parameter | Value | Rationale |
|:----------|:-----:|:----------|
| `DEFAULT_RATING` | `1500.0` | Neutral starting rating |
| `GLICKO_INITIAL_RD` | `350.0` | Maximum initial uncertainty |
| `GLICKO_MIN_RD` | `80.0` | Floor preventing overconfidence so new evidence still matters |
| `GLICKO_TAU` | `0.5` | Moderate volatility responsiveness |
| `GLICKO_C_PER_WEEK` | `18.0` | Gentle dormancy RD growth (~80 → ~111 over 4 months, ~152 over 1 year) so anchor calibration survives gaps between bursts |
| `GLICKO_INITIAL_VOLATILITY` | `0.06` | Standard Glicko-2 starting volatility |

### 3.2 Read-Time Dormancy & Conservative Ordering

- **Effective RD**: `min(350.0, sqrt(rd^2 + 18.0^2 * weeks_since_last_comparison))` is computed at read time without mutating stored state.
- **Conservative Rating**: `elo_rating - 2 * effective_RD` is used for default leaderboard ordering, preventing small-sample lucky streaks from outranking well-tested anchors. Models with `effective_RD > 200` are marked provisional.

---

## 4. Derived vs. Explicit Comparisons

### 4.1 Immutable Rating Ballots & Normalized Weights

When a user submits star ratings for $k$ translations on a query, they form one immutable `RatingBallot` period evaluated simultaneously from the same pre-period state:
- Each derived pair receives `evidence_weight = 1.0 / max(1, k - 1)`, preventing a 6-model ballot from producing quadratic RD contraction compared to a 4-model ballot.
- **Fractional derived scores** (`_gap_to_score` in `app/services/vote_service.py`):
  - `gap >= 4` (`3★ vs -1`): `1.0`
  - `gap == 3` (`2★ vs -1`): `0.95`
  - `gap == 2` (`3★ vs 1★` or `1★ vs -1`): `0.85`
  - `gap == 1` (`3★ vs 2★` or `2★ vs 1★`): `0.70`
  - Equal ratings: `0.5` (tie)

### 4.2 Difficulty-Aware `3★ vs 3★` Tie Rule

Query difficulty (`easy`, `medium`, `hard`, `unknown`) is estimated via model-adjusted rating residuals in `get_query_difficulty()` (`app/services/stats_service.py`) and passed into vote derivation:
- **`-1 vs -1`**: Always skipped (both unusable).
- **`3★ vs 3★` on `easy` / `unknown` queries**: Skipped (ceiling effect, not comparative skill).
- **`3★ vs 3★` on `medium` / `hard` queries**: Recorded as a `0.5` tie (both models succeeded on a challenging prompt).

### 4.3 Explicit Comparisons Supersede Derived Pairs

Quick Compare (`/compare`) surfaces close pairs (`>= 2★`, rating gap `< 2`), prioritized by ELO closeness, RD uncertainty, pair hunger, and a same-rating bonus.
- Explicit A/B verdicts are recorded at full weight (`1.0`) with binary/tie scores (`1.0`, `0.0`, `0.5`).
- To avoid double-counting the same two translations (e.g., scoring a `3★ vs 2★` pair both as a `0.70` derived outcome and a `1.0` explicit outcome), **an explicit comparison supersedes any derived comparison for the same `(user_id, translation_a_id, translation_b_id)` pair** during both live updates and full rebuilds.

---

## 5. Single-User Acquisition & Pool Management

- **30-Model Active Cap**: `models.yaml` is capped at ≤ 30 active models (enforced by `tests/test_config.py`) so single-user votes are not diluted across obsolete or low-quality entries.
- **Single-Variant Screening**: Unproven or budget-tier models are screened at a single default temperature (`T1.0`) before activating a low-temperature (`T0.3`) variant.
- **Burst Session Selection** (`app/services/acquisition_policy.py`): Combines high-RD target models with low-RD calibrated anchors under cost caps, and selects queries maximizing missing target coverage, difficulty diversity, and historical rating discrimination.
