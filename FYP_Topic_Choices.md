# GNSS LQLC FYP — Conference Paper Topic Choices (For Group Discussion)

**Goal:** Turn our GNSS Log-Quadratic-Log-Cosh (LQLC) FYP into a publishable GNSS conference paper (e.g., ION GNSS+, IEEE/ION PLANS, ION ITM, or ENC) while ensuring next week's Interim Report forms Sections 1–3 of the paper.

---

## Quick Comparison Table

| Option | Focus | Novelty / Paper Strength | Difficulty & Sem-2 Data Need | Best If Our Group Wants… |
| :--- | :--- | :---: | :--- | :--- |
| **1. Geometry-Guarded Adaptive LQLC** *(Recommended #1)* | Instant (`0–5 s`), truth-free scale `s` adaptation with `VDOP` safety guard | **High** (clean method + negative proof) | **Medium** (needs RTK/UrbanNav ground truth + Huber/Cauchy/IGG-III baselines) | Best balance of publishability, clear math, and reuse of existing `run1`–`run28` work |
| **2. Temporally Smooth LQLC (No IMU)** | Accurate + jump-free trajectory using Doppler / epoch-to-epoch consistency | **High** (solves real urban jumpiness) | **Med–High** (needs dynamic UrbanNav trajectories + Doppler/carrier-rate) | Visual before/after trajectory plots on moving HK urban routes |
| **3. Failure Modes & Safe Envelope of LQLC** | Diagnostic theory paper: why MLE `s`, MAD, LOO, and correlated NLOS break LQLC + safe fallback | **Med–High** (strongest when merged into Option 1) | **Low–Med** (already ~60% proven in our archived runs + synthetic stress tests) | Lowest coding risk & rock-solid viva defense |
| **4. Lightweight Physics-ML Regime Switcher + LQLC** | Tiny interpretable tree/classifier picks LQLC regime in `<1 ms` from physics features (`C/N0`, `VDOP`, residuals) | **Medium** (reviewers scrutinize generalization) | **High** (needs diverse labeled train/test urban datasets to avoid overfitting) | An ML + GNSS hybrid angle for CVs |

---

## Summary of Each Choice

### Option 1 (Recommended #1): Geometry-Guarded, Truth-Free Adaptive Weighted LQLC
* **Working Paper Title:** *"Geometry-Guarded Adaptive Log-Quadratic-Log-Cosh (LQLC) Estimation for Truth-Free Urban GNSS Single-Point Positioning"*
* **Core Idea:** Fixed-`s` LQLC has a built-in trade-off: small `s` (`0.3–1 m`) suppresses urban multipath (To Kwa Wan / TST), but on clean open sky (Sai Sha) it down-weights low-elevation clean satellites and worsens vertical scatter by **2.2×**. We combine an elevation/constellation prior (`run20`), an instant worst-residual check, and a `VDOP` guardrail to adapt `s` on the fly in `0–5 s` with **zero ground truth** — backed by a negative proof explaining why offline MLE `s`, MAD, and Leave-One-Out fail.
* **Key Watch-out:** Snapshot residual-only methods hit a hard ceiling if >35% of satellites have correlated NLOS simultaneously (we state that boundary explicitly).

### Option 2 (Strong #2): Temporally Regularized LQLC for Jump-Free Urban GNSS (No IMU)
* **Working Paper Title:** *"Temporally Regularized LQLC Single-Point Positioning for Jump-Free Urban GNSS Without External Sensors"*
* **Core Idea:** Single-epoch SPP jumps wildly second-to-second in Hong Kong urban canyons. Pair LQLC pseudorange weighting with a lightweight Doppler (`D1C`) / constant-velocity epoch-to-epoch consistency check so positions stay both accurate and smooth — no IMU or RTK base required.
* **Key Watch-out:** Needs dynamic urban datasets with Doppler/velocity measurements in Semester 2.

### Option 3 (Safest Viva / Diagnostic Angle): Failure Modes & Safe Operating Envelope of LQLC
* **Working Paper Title:** *"When Robust Scale Selection Fails: Vertical Observability Collapse and Correlated-NLOS Limits of LQLC in Urban GNSS"*
* **Core Idea:** Rigorously prove when LQLC works and when it breaks: why offline MLE `s` (`9.5–36.3 m`) is 10–100× too wide for urban canyons, why MAD and exact LOO collapse `VDOP` on open sky, the correlated-NLOS breakdown limit, and a clean safe-operating-envelope fallback to WLS.
* **Key Watch-out:** Strongest when merged into Option 1 as Section 2 ("Why Naive Adaptation Fails") rather than standing alone without a proposed adaptive fix.

### Option 4 (ML + Physics Hybrid): Interpretable Physics-Feature Regime Switcher for LQLC
* **Working Paper Title:** *"Zero-Latency Adaptive LQLC via Lightweight Physics-Informed Environment Classification"*
* **Core Idea:** Feed 5–6 physical per-epoch cues (satellite count, `VDOP`, elevation spread, `C/N0` spread, LS residual skew) into a tiny interpretable classifier (shallow decision tree / logistic regression) to switch LQLC's scale regime in `<1 ms`, protected by a hard `VDOP` floor.
* **Key Watch-out:** Highest data requirement — needs multiple labeled train and held-out test routes (e.g., PolyU UrbanNav) in Semester 2 to avoid overfitting.

---

## Recommendation for Our Vote
* **Best overall pick:** **Option 1** (absorbing Option 3's negative proof as our motivation section).
* **Alternative pick:** **Option 2** if our supervisor specifically wants dynamic moving trajectories and low jumpiness as the headline metric.
