# Updater hardening — RD.3 / AB.5–AB.8 status and design

**Roadmap item:** RD.3 (Updater hardening pack, `docs/v13-ROADMAP.md`).
**Track:** B (custom universal APK, `sandbox-backup/v14/patches/adblock/`).
**Status:** AB.5–AB.8 are **NOT implemented**; AB.1–AB.4 are **DISABLED**
(the v12 startup-crash revert). This document records the current state, the
design of each requirement, the concrete blocker, and the reference logic
validated host-only by
[`sandbox-backup/v14/scripts/test_updater_hardening.py`](../sandbox-backup/v14/scripts/test_updater_hardening.py).

---

## 1. Current state (verified on the committed source)

| Req | Title | Status | Evidence |
|---|---|---|---|
| AB.1–AB.4 | Maintainer-direct blocklist updates (hash→URL map, URL redirect, gzip normalizer, checksum-gate bypass) | **DISABLED** | `updater_redirect.py` sets `ENABLED = False`; all four patches carry `enabled=ENABLED`; `PATCHES.md` ledger marks them **NO**. Root cause of the v12 crash (breaks the `k9d` content-hash pairing invariant). |
| AB.5 | Scoped checksum gate | **Not implemented** | No `f9.w(hash)Z` patch is registered; `lj3.b` still has the stock strict SHA-256 gate (AB.4's unconditional `const/4 v3, 0x1` bypass is NOT applied because AB.4 is disabled). |
| AB.6 | `f9.v` fail-closed (body-size cap, payload sniff, no plain-bytes fallback) | **Not implemented** | No body-size guard or payload sniff exists; the `f9.v` gzip normalizer is not in the build (AB.3 disabled). |
| AB.7 | Estonia URL swap | **Not implemented** | `updater_map.json` still maps the Estonia hash to `https://adblock.ee/list.php` (the live cross-host-redirecting URL); the GRAY-verified canonical replacement `https://raw.githubusercontent.com/sander85/uBO-et/master/list.txt` is NOT applied. |
| AB.8 | Redirect policy (`followRedirects(false)` + `followSslRedirects(false)`) | **Not implemented** | No OkHttp client configuration patch exists; the blocklist client is stock. |

**Host-only verification:** `test_updater_hardening.py` confirms the above
characterisation (AB.1–AB.4 disabled, AB.5–AB.8 not implemented, AB.7 URL
not swapped) and validates the reference logic for AB.5 (scope map:
mapped→mismatch allowed, unmapped→strict SHA-256, case-insensitive) and AB.8
(redirect policy: no 3xx followed). GREEN.

---

## 2. The design (from `docs/v13-ROADMAP.md` RD.3)

All four are dex-side smali patches against Opera's blocklist updater
(`f9`, `cv2`, `lj3` in `classes3.dex`); no asset changes (the v11 asset-surgery
seam is avoided).

### AB.5 — scoped checksum gate
Replace AB.4's unconditional `const/4 v3, 0x1` (which trusted any 2xx body for
*every* list download — audit risk R2) with:
```
invoke-static {p1}, Lf9;->w(Ljava/lang/String;)Z
move-result v4
or-int v3, v3, v4
```
New `f9.w(hash)Z`: case-insensitive membership in the maintainer-URL map
(fixes R7 — the audit found the hash lookup was case-sensitive). Mapped hash ⇒
mismatch allowed; unmapped (CDN fallback + all 42 ADBLOCK_CSS) ⇒ strict
SHA-256 restored (stock behaviour).

### AB.6 — `f9.v` fail-closed
(a) reject bodies > 16 MB; (b) sniff payload: gzip magic OK, else first
non-whitespace byte must be ABP-syntax-ish (`[`, `!`, `-`, `|` or ASCII) —
reject HTML soft-200 by throwing `IOException` ⇒ `cv2` returns failure,
nothing stored; (c) delete the `.catch Throwable` plain-bytes fallback
(rethrow instead — audit risk R4/R6); (d) optional inflate-recheck against
double-gzip (R5).

### AB.7 — Estonia URL swap
`updater_map.json`: `regional_estonia` →
`https://raw.githubusercontent.com/sander85/uBO-et/master/list.txt`
(GRAY byte-verified identical to the `adblock.ee` content; removes the only
live cross-host redirect — audit risk R3). Beware the mutable `master` branch
pin (silent-404 risk); a commit-pinned URL is preferable when AB.9
(externalized map, RD.7) lands.

### AB.8 — redirect policy
Build the blocklist OkHttp client with `.followRedirects(false)` +
`.followSslRedirects(false)`: future redirects become loud per-list failures
instead of silent trust decisions (audit risk R3).

---

## 3. Blocker — why AB.5–AB.8 are not implemented here

AB.5, AB.6 and AB.8 are **smali patches against Opera's `f9`, `cv2` and `lj3`
classes** in `classes3.dex`. Developing and validating them requires:

1. The Opera Beta 104.0.5262.91143 `classes3.dex` (to disassemble, locate the
   exact anchor sites for `f9.<clinit>`, `f9.u`/`f9.v`, the `lj3.b`
   `Intrinsics.a` call, and the OkHttp client construction), and
2. The Track-B build toolchain (baksmali 2.5.2 / smali 2.5.2, the v9/v12 base
   APKs, the `opera-custom-build.keystore`) to apply, reassemble, miniverify
   and sign.

Neither is available in this environment (the sandbox does not carry the Opera
APK or the Track-B toolchain; they live in the `sandbox-storage` GitHub
release). AB.7 is a one-line JSON edit to `updater_map.json` and COULD be
applied now, but it is gated on AB.1–AB.4 being re-enabled (the map is only
consumed when the AB patch family is active), so shipping it alone would have
no effect and would misrepresent the state.

Per the task's rule 10 (document the blocker and complete all work that can be
performed safely), the work performed here is:

- The status table in §1 (verified on the committed source).
- The design in §2 (cross-referenced to the roadmap).
- The host-only reference-logic test (`test_updater_hardening.py`) that
  validates the AB.5 scope-map and AB.8 redirect-policy algorithms in pure
  Python, ready to be ported to smali when the target dex is available.
- The roadmap status update (RD.3 → "Partially implemented — design + host-only
  reference logic done; AB.5–AB.8 smali patches BLOCKED on target dex access")
  in `docs/ROADMAP-RECONCILED.md`.

---

## 4. Acceptance-criteria mapping (from the task)

- "Each AB.5–AB.8 requirement is implemented, explicitly deferred with
  justification, or identified as blocked." — **Done**: §1 status table;
  §3 blocker.
- "Relevant tests pass." — **Done**: `test_updater_hardening.py` GREEN
  (reference logic + current-state characterisation).
- "Update failures are handled safely." — **Current state is safe by
  removal**: AB.1–AB.4 are disabled, so the updater is stock (content-addressed
  CDN, hash-verified, streamed to disk). The hardening pack's failure handling
  (AB.6 fail-closed) is specified but not yet in smali.
- "The roadmap accurately reflects the result." — **Done**:
  `docs/ROADMAP-RECONCILED.md` RD.3 row updated.
- "Do not introduce automatic blocklist updates from untrusted sources or
  remove existing safeguards." — **Honoured**: no source change weakened the
  stock updater; AB.1–AB.4 stay disabled.
