# 11 — GitHub Collaboration Guide

This guide keeps all four students coding in parallel inside `akash-k-23/Blanket-Run` without overwriting each other's files or breaking `main`.

---

## 1. Branching Strategy

Use **short-lived feature branches** off `main` (GitHub Flow — ideal for a hackathon):

- `main` — Always runnable, demo-ready, passes Pytest + `sam validate --lint`. **Never push directly to `main`.**
- `feat/m1-<short-topic>` — Member 1 (e.g., `feat/m1-jwt-auth`, `feat/m1-shelter-verify-ui`)
- `feat/m2-<short-topic>` — Member 2 (e.g., `feat/m2-atomic-reservation`, `feat/m2-inventory-ui`)
- `feat/m3-<short-topic>` — Member 3 (e.g., `feat/m3-hysteresis-engine`, `feat/m3-sam-template`)
- `feat/m4-<short-topic>` — Member 4 (e.g., `feat/m4-otp-workflow`, `feat/m4-hash-ledger`)
- `fix/<module>-<bug>` — Bug fixes
- `docs/<topic>` — Architecture/README updates

### Branch Lifetime Rule
Merge small PRs every **4–8 hours** (avoid giant multi-day branches!).

---

## 2. Commit Message Convention

Use Conventional Commits so history stays readable for evaluators checking individual contributions:

```text
<type>(<scope>): <imperative summary>

Examples:
feat(identity): implement JWT login and RBAC dependencies
feat(inventory): enforce atomic conditional stock reservation
feat(weather): add 2-consecutive-reading hysteresis engine
feat(ledger): compute canonical SHA-256 hash chain on append
test(custody): verify 5th invalid OTP locks record atomically
docs(architecture): clarify over-receipt resolution rules
fix(requests): preserve reserved qty when requirement is lowered
```

Types: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
Scopes: `identity`, `inventory`, `weather`, `requests`, `handover`, `otp`, `ledger`, `investigations`, `sam`, `core`, `ui`.

---

## 3. File-Ownership Rules (Zero Merge Conflicts)

| Shared File (High Conflict Risk) | Protocol |
|---|---|
| `backend/app/main.py` | Created once in Phase 0 with all 4 router stubs mounted (`identity`, `inventory`, `shelter_requests`, `custody_ledger`). Rarely edited afterward. |
| `backend/app/core/*` | Agree changes in team chat first; announce before editing; tiny dedicated PR reviewed by 1+ teammate. |
| `backend/requirements.txt` | Keep packages grouped by section (`# core`, `# m1`, `# m2`, `# m3`, `# m4`). Sort alphabetically within sections. |
| `backend/app/core/indexes.py` | Calls each module's own `ensure_indexes(db)` function — edit indexes inside your own module folder! |
| `frontend/src/App.jsx` | Created once in Phase 0 with all 4 feature route prefixes mounted. Add sub-routes inside your own feature folder where possible. |
| `.env.example` | Only add keys with clear placeholder values. **NEVER commit `.env`!** |

---

## 4. `.gitignore` Checklist (Create in Phase 0)

Ensure these are ignored from the very first code commit:
```text
.env
.env.local
__pycache__/
*.pyc
.pytest_cache/
.venv/
venv/
.aws-sam/
node_modules/
dist/
coverage/
*.log
```

---

## 5. Pull Request (PR) Workflow & Checklist

1. Pull latest `main` and rebase/merge into your feature branch:
   ```bash
   git checkout feat/m2-atomic-reservation
   git fetch origin
   git rebase origin/main
   ```
2. Run local checks before opening PR:
   - `pytest` (all tests in your module + existing suite)
   - `sam validate --lint` (if `template.yaml` or `handlers/` changed)
   - `npm run build` (if `frontend/` changed)
3. Open PR on GitHub with:
   - **Title:** Matching Conventional Commit format
   - **Summary:** 2–4 bullets (what changed, which API/collection touched)
   - **Test evidence:** Screenshot or pasted Pytest output
   - **Impact check:** Does this change a cross-module service contract or API schema? If yes, tag affected member(s)!
4. Require **at least 1 teammate approval** (quick 3-minute review, checking for secrets/OTP leaks, atomic guards, and ledger calls).
5. Use **Squash and merge** (or Merge commit if preserving granular demo commits — recommend **Squash and merge** per feature PR for clean `main` history while keeping author attribution!).

---

## 6. Daily 5-Minute Sync Protocol (Hackathon Cadence)

Twice per day (or start + mid-day):
1. What PRs merged since last sync?
2. Any breaking change to `04_API_SPECIFICATION.md` or internal service contracts?
3. What is each member merging next?
4. Any blocker (MongoDB `rs0`, Open-Meteo access, SAM lint warning)?

If an API contract or schema changes during implementation, **update the relevant doc in `architecture/` in the same PR** so documentation never drifts from reality.
