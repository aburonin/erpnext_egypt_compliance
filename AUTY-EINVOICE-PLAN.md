# Auty ERP — Egyptian e-invoicing plan (draft, not approved)

Written 12 Dec 2026. Base: fork `aburonin/erpnext_egypt_compliance` of
`Axentorllc/erpnext_egypt_compliance`, branch `version-16`, release v16.1.0 (`6d4bd4d`).
Target: the New-Corp product bench (`aburonin/New-Corp`, Frappe v16.55.2, ERPNext v16.54.0,
apps: frappe erpnext hrms egypt_accounting crm telephony helpdesk insights + listing_tracker).

## 1. What the upstream app already has (read from the code, not run yet)

- Sales Invoice: checks before submit (`doc_events.before_submit`), JSON build (`einvoice_schema.py`,
  pydantic v2), send / status / cancel (`einvoice_submitter.py`, `main.py`), hourly batch send and
  status fetch, and alerts for unsigned or unsent invoices (`scheduler_events.hourly_long`).
- POS Invoice e-receipt (`ereceipt_schema.py`, `ereceipt_submitter.py`, DocType `ETA POS Connector`).
- DocTypes: ETA Settings, ETA Connector, ETA POS Connector, ETA Log (+ documents), ETA Details,
  ETA Tax Type, ETA UOM, ETA Activity Code. Role `ETA Manager`. Workspace, dashboard, status report.
- Signing: the server does not sign. A Windows program fetches invoices
  (`eta_signer.get_invoice_names_to_sign`, `get_eta_invoice_for_signer`) and posts the signature
  back (`set_invoice_signature`). The signer is a zip download; its source is not published.
- Size: about 4,400 lines of Python, 17 whitelisted methods, 2 test files (schema and pre-checks).
- Licence: `license.txt` says GPLv3; `hooks.py` says `app_license = "CC"` (metadata mismatch).

## 2. Known problems to fix (upstream, open on 12 Dec)

| Ref | Problem | Why it matters to us |
|---|---|---|
| #126 | Whitelisted ETA methods do not check the caller's permission | We sell permission control; Egypt Accounting hides invoices by treasury |
| #105 | Amended Sales Invoice carries the old ETA data | Wrong data sent to the Tax Authority |
| #106 | ETA UOM not synced with ERPNext UOM | Rejections for unmapped units |
| #77 | Return receipt v1.2 not supported | POS refunds |
| PR #123–#125 | ETA blocks companies/users that do not use e-invoicing | Many clients will not use it on every company |
| PR #79, #101, #102 | "Critical bugs in v1.5", address crash, msgprint order | Review and take what still applies |
| — | Almost no tests for send, status, cancel, signing | We need them before a pilot |

## 3. Where it meets New-Corp (must be checked on a real bench)

- **Egypt Accounting** overrides the Sales Invoice and POS Invoice classes
  (`TreasurySalesInvoice`, `TreasuryPOSInvoice`), adds invoice visibility rules
  (`permission_query_conditions`, `has_permission`) and a three-level approval workflow.
  ETA's `before_submit` and hourly jobs must work with both: send only finally approved invoices,
  and never show invoices to a user that treasury visibility hides (signer endpoints, status report).
- **New-Corp access control** (listing_tracker `security/app_access`, per-area read roles from D-split):
  decide how `ETA Manager`, the EG Compliance workspace and the signer user fit in.
- **CI image**: add the app to `ci/erpnext-ci-image.version` (REF + COMMIT), the Dockerfile and the
  `sites/apps.txt` assertion in `.github/workflows/erpnext-ci.yml`, installed after `egypt_accounting`.
- **Python dependency**: pydantic v2 must be in the image.

## 4. Plan — shortest path (owner, 12 Dec: no extra time)

Rule: only work that stops a correct invoice reaching the Tax Authority goes first.
The Tax Authority's test system is the check; Odoo's `l10n_eg_edi_eta` is looked up only when
it rejects something. Each step is one pull request, built by a builder and checked by an auditor.

| Week | Step | Done when |
|---|---|---|
| now | Owner: ETA test-system client ID/secret, signing token + certificate, EGS item codes | Keys and token in hand (outside our control; the real critical path) |
| 1 | Install on a New-Corp bench with Egypt Accounting; fix only blockers: #126 permissions, #105 amended invoice, send only after final approval; pin in New-Corp CI | Invoice can be submitted and sent from a New-Corp site |
| 2 | Tax Authority test system: send, status, cancel, credit note; fix every rejection | Real round trips pass, evidence saved |
| 3 | Pilot with one client firm | Live invoices accepted |

For testing, use Axentor's own Windows signer as is. Replacing it (ekSigner Apache-2.0 or
signing-agent MIT) is decided before selling, not before the pilot.

**Deferred until after the pilot:** e-receipt (POS) and return receipts (#77), the full fake-server
test suite, the Odoo field-by-field comparison, our own signer, the access-control area design,
#106 and the other upstream PRs unless the test system needs them.

## 5. Decisions needed from the owner

1. Glue code: in the fork for now; split into `auty_einvoice` only if it grows.
2. Send rule: after final approval (recommended).
3. Status of the ETA test-system keys and the signing token.

## 6. Not verified yet

The app has not been installed or run. Nothing here is proven against the ETA system.
Who uses Axentor's app in production is not known.

## 7. Owner decisions (12 Dec 2026)

- **Shortest path:** only work that blocks a correct invoice goes first (section 4).
- **Many client firms:** ETA keys, the e-seal token and EGS item codes belong to each client firm.
  Each client registers "Auty ERP" in its own ETA profile and enters its keys in its own Auty site.
  This is a per-client onboarding step (checklist + setup service), not a one-off for Auty.
- **Test taxpayer:** the owner's own firm (option a). Its ETA test-system account is used for
  development and week-2 acceptance. Owner steps: check whether the firm is already on the ETA
  portal; if not, get an e-seal (Egypt Trust, MCDR, Fixed Misr, Tawtheeq or Orange) and self-register
  at https://profile.preprod.eta.gov.eg/signup; then Register ERP "Auty ERP" in
  https://preprod.invoicing.eta.gov.eg and keep the client ID and secrets in a password manager.
- **Also ask ETA** (einvoice-support@efinance.com.eg, hotline 16395) whether software vendors can
  get a test account without being the taxpayer (not verified).
- **Models (owner, 12 Dec):** builders `gpt-6.2-sol:medium`, auditors Claude Opus (fresh session).
- **Later (before hosted clients):** central signing for many clients' seals on one server.

## 8. Status (12 Dec 2026, evening)

- Week 1 built: fork PR aburonin/erpnext_egypt_compliance#1 (head 12d6096), New-Corp PR #134 draft
  (head 9648de3). Local: 59 fork tests, 918 New-Corp tests pass; mutation proofs; e2e with mocked ETA.
- Blocked: hosted CI image r3 build needs disk (docker host < 9 GB free). Owner to choose what to delete.
- Audit running (Opus, fresh session). Open: earlier Auditor-step warning for missing ETA data;
  production signer access.
- Lanes 2/3 drafts in ~/Projects/auty-product (local git): accounting-firms scope (5 owner questions),
  ETA client onboarding EN/AR.

## 9. Handoff (12 Dec 2026, 20:05)

- Audit fixes B2, B3, N1, N3, N4, N5 committed and pushed: fork auty/week1-fixes head a656f0b
  (PR #1); New-Corp feat/eta-einvoice-install head becfb9d pins a656f0b (PR #134, draft).
  Follow-ups N2, N6–N10 in the fork's progress.md.
- NEXT: (1) N6 rerun on an eic bench from image r2 (no docker build): fork suite, both permission
  mutations, New-Corp suite + e2e at a656f0b; update PR bodies. (2) Opus re-audit of the fix commits.
  (3) Hosted CI: runner needs image r3 → needs disk (owner to approve deleting postiz-app image,
  stopped openseo containers, new-corp-erpnext-ci:v16.54.0-r1). (4) Merge fork PR, re-pin New-Corp
  to the merge commit (N7), merge #134.
- Builder model: gpt-6.2-sol:medium. account-4 hit its usage limit; the old Director session's
  subagent registry did not know `openai-codex/gpt-6.2-sol` (added after it started), so a fresh
  session must launch the N6 run on openai-codex/gpt-6.2-sol:medium.
- Open owner decisions: disk deletions; earlier Auditor-step warning for missing ETA data;
  accounting-firms scope questions (~/Projects/auty-product/scopes/accounting-firms.md).

## 10. Status (12 Dec 2026, late)

- N6 rerun done at a656f0b (65 fork pytest + 4 Frappe, 918 New-Corp passed / 2 skips, mutations fail
  as intended). Evidence commit 488c5fc. Re-audit (Opus): code APPROVED, no blocking findings.
- Only blocker left: B1 hosted CI (r3 image needs runner disk; owner approval pending).
- Week-2 follow-ups: F1 local cancel vs ETA cancel (recommend: block local cancel while ETA status is
  Valid/Submitted; owner decision), F2 one bad invoice aborts hourly batch + silent drop after window,
  F3 live + batch overlap on backdated invoices, F4 evidence wording (permissions-mutation.md:32).
- Industry coverage research running: ~/Projects/auty-product/coverage/.

## 11. Week 1 merged (14 Dec 2026)

- Disk freed (owner-approved cleanup). CI image new-corp-erpnext-ci:v16.54.0-r3 built locally on the
  runner host (ci/build-local-image.sh; repo secret NEW_ERP_READ_TOKEN is missing, so the hosted
  build workflow cannot run — owner may add it).
- PR #134 CI rerun: erpnext-integration, law-office-integration, integration-tests, fast, frontend all green.
- Merged (merge commits): fork PR #1 → auty/version-16 at f4ceb80; New-Corp PR #134 → main at f85a3c2.
- N7 deferred: New-Corp still pins EGYPT_COMPLIANCE_REF=auty/week1-fixes @ a656f0b (reachable from
  auty/version-16). Keep that branch. Re-pin to auty/version-16 with the next image revision (r4).
- NEXT (week 2): ETA preprod connection (needs owner test keys), F2, F3, F4; owner decisions F1,
  Auditor-step warning, test taxpayer, first industry, drafts-only rule.

## 12. Week 2 batch fixes merged (14 Dec 2026)

- F2 (per-invoice skip + daily unsent check), F3 (Live 1-hour guard, new field eta_signed_at), F4(a) wording:
  fork PR #2 merged into auty/version-16. Audit week2-batch-audit.md (B1 fixture filter) → fixed → re-audit APPROVE.
- Follow-ups (in fork progress.md): N1 daily check noisy/Error-Log only; N2 failed invoices take batch slots;
  N3 naive local time in guard; N4 no per-company isolation in daily check; N5 copy-clear list; I2 whole-submission
  ETA rejection still aborts batch; I3 pre-existing broken log_error(...).format in main.py:130.
- New-Corp not yet re-pinned to the merge (needs image r4; do with N7).
- Waiting on owner: ETA test keys + test taxpayer, F1, Auditor-step warning, first industry, drafts-only rule.

- Owner decision (14 Dec): Auditor-step warning when ETA data is missing = YES, warning only (no block). Week-2 item.

## 13. Industries plan (owner, 14 Dec)

- No real pilot customers: use simulated pilots (fictional Egyptian company, scripted month, agents act
  as each role via the browser, checks after each day: books balance, approval chain, ETA (mock until keys), permissions).
- Order: (1) shared drafts-only rule in egypt_accounting (builder run e1f244f0, worktree
  ~/Projects/worktrees/drafts-only, branch feat/industry-drafts-only; phase 1 design → Director approval → build);
  (2) training centres (lms) + accounting firms (audit_management) in parallel, each with a simulated pilot;
  (3) car service centres.

## 14. Handoff (14 Dec 2026, evening)

- Done today: disk cleanup (Docker 52 GB free; SSD 16 GB), r3 image built locally, week 1 merged
  (fork f4ceb80, New-Corp main f85a3c2), week-2 batch fixes merged (fork PR #2 → d0cf7e9; audits
  week2-batch-audit.md + week2-batch-reaudit.md).
- NEXT (1): drafts-only rule. Builder run e1f244f0 on openai-codex-account-4 failed at start (usage
  limit), nothing changed. Relaunch the SAME task (see run e1f244f0 task text: phase 1 design →
  contact_supervisor → phase 2 build) in worktree ~/Projects/worktrees/drafts-only (branch
  feat/industry-drafts-only @ origin/main 63459a3) on `openai-codex/gpt-6.2-sol:medium`. That provider is
  in a fresh session's registry only (`pi --list-models`); accounts 2/3 are not registered.
- Then (2): simulated pilots for lms (training) + audit_management (accounting firms), section 13.
- Week-2 e-invoicing still open: Auditor-step ETA warning (owner: YES, warning only), N1–N5/I2/I3
  follow-ups, N7 re-pin New-Corp with image r4, ETA preprod once owner has test keys (owner's own firm).
- Owner decisions open: F1 (recommend block local cancel while ETA Valid/Submitted).

## 15. Drafts-only rule: owner decisions (14 Dec, relayed via intercom from owner-laptop-grenga)

- Builder now Claude Sonnet 5.5 (owner OK; this session cannot reach the GPT account with quota). Continuation
  run e886c917 finishes tests + opens the PR on aburonin/new-erp (branch feat/industry-drafts-only). DO NOT MERGE
  until both items below are designed and approved.
- (1) Loophole (caller sets frappe.flags.in_migrate/in_install → gate off): CLOSE IT, but assess first. Opus
  read-only assessment running (run 9711c6c6): flags, legitimate install/migrate/patch posting paths in all apps,
  impact map, fix options. Then Director approves a design → build → Opus re-audit.
- (2) Who may create draft invoices: configurable per employee/role from the Access tab / access-group screen
  (not hard-coded). Default off (strict), changeable by System Manager / Management only, audit trail of changes,
  Arabic + English labels, tests. Drafts still need the full 3-step approval. Design after the builder run ends.

- 14 Dec late: PR #37 (new-erp) open, not merged (9 new tests OK; full suite needs a 16.62 image). Loophole assessment saved: evidence-audits/gate-loophole-assessment.md (recommend D1+D3+D4). Draft-preparer design: auty-product/designs/draft-preparer-right.md (recommend option A, ~7 days). Both wait for owner answers.
- Owner request (intercom): per-industry plans + architecture decision written: auty-product/designs/industry-app-plans.md, industry-app-architecture.md (c11d8f4). Recommendation C2. No industry build until owner decides.

## 16. Architecture DECIDED by owner (14 Dec, intercom): hybrid with auty_core

- Apps: auty_core (Access tab, apps screen / sign-in landing, drafts-only helper; no business features);
  listing_tracker slimmed; market_map own app; glass own tiny app (per-user on-screen toggle, admin default,
  replaces newcorp_glass on Nefroot/Kaftana/Niba); egypt_accounting = accounting/tax + approval gate; every
  industry a separate app on auty_core.
- Delete hard-coded HIDDEN_MODULES / HIDDEN_DOCTYPES; admins hide modules per user/group from the Access tab.
- Loophole fix must also cover listing_tracker security/access_rules.py system_context() (same flag trust;
  the assessment listed it only as "reads the flags", line 123 — treat as access-control bypass).
- Split BEFORE any industry build. Sequence: ownership map (auty-product/designs/app-ownership-map.md, Sonnet
  run be5bf601) → Opus audit of the map → Director approval → build in small tested steps. Report map summary
  and verified cost to owner (owner estimate 1–1.5 weeks).
- Still pending owner answers: loophole fix (narrow vs remove; treasury/feature guards), 4 "May prepare
  drafts" questions, architecture-paper questions 2-8. r4 image and PR #37 (not merged) unchanged.
- Owner (intercom, 14 Dec): lms + ury deferred to the very end (AGPL; may be rebuilt as own apps); GPL and MIT accepted; shared-site question postponed to last; still open: licence emails (baby_care, PropMS), checklist sign-off, legal review, images. Proposed order sent for confirmation: audit firms, car service, gyms, schools, retail POS, food manufacturing, distribution, clinics, nurseries, then lms/ury.
- Owner (intercom): one image per industry (combined only for a real two-industry client). baby_care = MIT per upstream README:285 (verified via gh), unblocked; PropMS = GPL (LICENSE + README say GPL, hooks.py MIT; treat as GPL). Draft LICENSE-file request: auty-product/letters/ (not sent). Open with owner: checklist sign-off, legal review, site sharing (last), order confirmation, loophole fix choice, 4 draft-preparer questions.
- Owner (intercom): entry-checklist sign-off = Opus auditor per industry app before it enters an image, each recorded as an evidence file (auty-product/audits/entry-<app>.md). Legal review dropped. Site/server sharing still last. TODO after run 60c4f8e6: reflect both in industry-app-architecture.md.
- App-split document set committed in auty-product 014bce6 (map, inventory 1147 rows, app-split-migration.md, app-split-ci-check.md, app-split-build-plan.md, architecture DECIDED). Builder estimate (unaudited): 36-49 builder-days total; first cut 7.5 days + 1 audit day. Opus audit 2 running (d0483846). Next: fix findings → Director approval → report cost to owner → owner picks full vs first cut.
- Owner (intercom): HOSTING decided: one shared server; one Frappe site per company (own domain, DB, files, config, key); one bench/installation PER INDUSTRY running its industry image; one shared MariaDB. Plan routing, sizing, path to own server. Being written: auty-product/designs/hosting-layout.md (run 1ada655a); link it from industry-app-architecture.md after fix run 72c0abb5 ends.
- App-split set APPROVED by Director after 3 Opus audits (auty-product dc28d1d + approval commit). Cost (builder estimates, not audited): full split ~44 working days / ~11 weeks; first cut 7.7 builder-days + 1 audit day. OWNER TO CHOOSE: Option 1 full split first, or Option 2 first cut then industry apps on test sites (Director recommends 2). Hosting layout written (designs/hosting-layout.md): client sites have NO scheduled backups per ops repo (not verified on host) - asked owner. Next session: owner answers → start step 1 (registry hooks) with a builder; r4 image; PR #37 still unmerged; loophole fix + draft-preparer designs await owner answers.

## 17. HANDOFF 14 Dec (late) — owner decisions final; next session starts the build

Owner decisions (intercom, all final):
- SPLIT: Option 1, FULL split before any industry app. Step order: auty_core FIRST (Access engine, apps screen /
  sign-in landing, drafts-only entry point, CI duplicate/dependency check) → market_map → Glass (per-user button)
  → Access-tab-driven hidden-module guard → per-industry images → rehearsals on restored copies → live rollout.
  Each step small, tested, Opus-audited. Docs: auty-product/designs/app-split-build-plan.md (14 steps),
  app-split-migration.md, app-split-ci-check.md, app-ownership-map.md (+inventory). Map approved by Director
  after 3 Opus audits; all audit fixes applied (dc28d1d).
- LOOPHOLE FIX: narrow the exception (real CLI install/update only: no web request, no background job) + egypt
  context window + logging (D1+D3+D4 in evidence-audits/gate-loophole-assessment.md); SAME build hardens Treasury
  guard (treasury/access.py), feature switches (features/service.py) and the Access-tab system_context()
  (listing_tracker security/access_rules.py, guards.py, market_map_scorecard.py:69, setup/role_profile.py:9).
  Also fix test weakness: each of the 3 gate layers needs its own failing test (PR #37 mutation gap).
- MAY PREPARE DRAFTS: option A + answers recorded at top of auty-product/designs/draft-preparer-right.md.
- Industry order confirmed: audit_management, automotive_workshop, Frappe-Gymstack, education, POS-Awesome, fmc,
  van_sales, marley, baby_care; lms, ury last. baby_care letter: NOT to be sent (draft deleted).
- Hosting: shared server, one site+DB per company, one installation per industry (designs/hosting-layout.md).
- PR #37 (new-erp, drafts-only) stays UNMERGED until the r4 image (Frappe 16.62) and the update rehearsal pass.

Open with owner: backups for Nefroot/Kaftana/Niba (ops repo shows none scheduled; unverified on host); routing
(edge proxy vs per-domain tunnel rule); whether the "general" installation keeps hrms/crm/telephony/helpdesk/
insights.

NEXT STEPS (fresh session):
1. Build the r4 CI image (Frappe/ERPNext 16.62) → clean full-suite baseline → rehearsal 16.54→16.62 with approvals on.
2. Loophole fix design note (short, from the assessment) → Sonnet/GPT builder on new-erp + New-Corp → Opus audit.
3. Split step 1 per app-split-build-plan.md (registry hooks; invert core→tracker/market_map references), then
   step "create auty_core" (new repo aburonin/auty_core), CI check.
4. Draft-preparer grant after auty_core exists.
Builders: GPT if an account has quota in the new session (openai-codex/gpt-6.2-sol), else Sonnet 5.5; auditors Opus.
