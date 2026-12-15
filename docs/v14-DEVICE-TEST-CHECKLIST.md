# v14 device-test checklist — Opera Beta 104.0.5262.91143 custom universal APK

**Track:** B (custom universal APK, `sandbox-backup/v14/`).
**Build:** `OperaBeta-104.0.5262.91143-custom-v14-universal.apk`,
sha256 `0bab9fa5e8925b0634ff4e15a523eb8054f4687e9b54915a049e5fe6199329a1`.
**Signer cert SHA-256:** `62:C9:FA:6F:DA:E6:82:66:29:93:A5:AB:41:7C:71:17:79:D1:A0:BC:8F:F6:43:E4:4D:E5:20:11:87:A9:6A:DF`
(same as v9–v13 → in-place upgrade, no uninstall).
**Patch bundle:** 44 patches (40 enabled, 4 disabled) — ledger at
[`sandbox-backup/v14/patches/PATCHES.md`](../sandbox-backup/v14/patches/PATCHES.md).

**Verification status: PENDING.** No Android device or emulator was available
in the environment that produced this checklist (reconfirmed 2026-12-01: no
`adb`, emulator, Android SDK, or `/dev/kvm` present in the execution
environment). Every row below carries an explicit *static* / *runtime*
distinction. Static verification was performed on the signed artifact's own
bytes (opcode-level patch re-verification, miniverify register-type gate,
class-set equality, asset-byte-identity, bo3 exact-delta gate — see
`PATCH-NOTES-v14.md`). Runtime verification requires the device steps in §3
and has NOT been run. No feature is marked Passed without runtime evidence.

---

## 1. Feature → patch map

Each v14 feature named in the task brief is mapped to its concrete patch
implementation (patch ID, target smali, effect). "Static" = verified on the
signed APK's own dexes; "Runtime" = needs a device.

| Feature | Patch ID(s) | Target | Effect | Static | Runtime |
|---|---|---|---|---|---|
| **Opera startup (no crash)** | PT.1, PT.3 (v14 rewrite) | `bo3.smali` | invoke-only deletion of the Rewards + default-browser row-adds; consts kept as dead stores → verifier-clean | PASS (miniverify + bo3 exact-delta gate) | **PENDING** — must stay up past 5–10 s |
| Opera startup (skip onboarding) | P1 | `OperaApplication.smali` | `a()Z → return true` (skips T&C, default-browser prompt, CMP consent, interests, "Start browsing") | PASS (opcode-verified) | **PENDING** — first screen is the start page |
| Opera startup (splash) | P6, P7 | `SplashView.smali`, `ssi.smali` | white splash background, spinner never shown | PASS | **PENDING** — no 2 s loading circle |
| **Rewards** | PT.1 | `bo3.smali` | Rewards menu row never added (verifier-safe) | PASS | **PENDING** — main menu has no Rewards row |
| Rewards | P4 | `d37.smali` | rewards menu item gate → unconditional `goto` | PASS | **PENDING** |
| Rewards | P2.6 | `SettingsManager.smali` | `rewards_notifications` default OFF | PASS | **PENDING** |
| **Premium icons & wallpapers** | PA.1 | `k15.smali` | `k15.a()Z → true` (entitlement gate forced open) | PASS | **PENDING** — unlock flows succeed without points |
| **eSIM** | P5 | `d37.smali` | eSIM menu item gate → unconditional `goto` | PASS | **PENDING** — no eSIM item in main menu |
| eSIM | P2.7 | `SettingsManager.smali` | `esim_notifications` default OFF | PASS | **PENDING** |
| eSIM | PV.5 | `EsimTimeZoneChangeReceiver.smali` | `onReceive → return-void` | PASS | **PENDING** |
| **Default-browser notices** | PT.3 | `bo3.smali` | "Set Opera as default" settings row removed (verifier-safe) | PASS | **PENDING** — no default-browser row at top of Settings |
| Default-browser notices | P1 | `OperaApplication.smali` | first-run default-browser prompt skipped (part of onboarding skip) | PASS | **PENDING** |
| **Trending searches** | PD.3 | `SettingsManager.smali` | `enable_trending_searches` default OFF (stock 1) | PASS | **PENDING** — Search → General suggestions: trending off |
| **Premium VPN locations** | PV.1 | `ldn.smali` | `cnk.a(Map) → EMPTY_LIST` (entitlement-filtered list emptied; only Optimal/America/Asia/Europe remain) | PASS | **PENDING** — VPN server list shows only free locations |
| Premium VPN surfaces | P3, PV.2, PV.3, PV.6, PV.7 | `pfn`, `zfn`, `cgn.smali` | VPN upsell banner / VpnProBanner / restore-account button / reactivate + upsell banners GONE; `cgn.J0 → return-void` | PASS | **PENDING** |
| Ad-block defaults | PD.1, PD.4, PD.7, PD.9 | `SettingsManager.smali` | ad_blocking ON, tracker blocker ON, mode CUSTOM, 39 custom lists selected (no opera_fixes/allow-rules) | PASS | **PENDING** — Settings → Ad blocking shows custom lists |
| Secure DNS | PD.5, PD.6 | `SettingsManager.smali` | dns_over_https ON, mode 1 (Cloudflare) | PASS | **PENDING** |
| Cookies | PD.8 | `SettingsManager.smali` | accept_cookies = 2 (enabled, excluding third-party) | PASS | **PENDING** |
| Notification defaults | P2.1–P2.5, P2.8, P2.9, PT.2 | `SettingsManager.smali`, `rqd.smali` | 9 promo/rewards/esim/product-suggestion notifications default OFF; 7 notification-settings promo rows hidden | PASS | **PENDING** |
| Data collection | PD.2, PD.10 | `SettingsManager.smali`, `sb6.smali` | usage reports OFF; data-collection toggles grayed out | PASS | **PENDING** |
| Speed dial | PN.1 | `y2g.smali` | partner speed-dial component never applied (`d([B)V → return-void`) | PASS | **PENDING** — speed dial starts empty |
| Wallpapers/icons (gate) | PA.1 | `k15.smali` | entitlement gate → true (see above) | PASS | **PENDING** |
| **Disabled (v12 crash)** | AB.1–AB.4 | `f9`, `cv2`, `lj3.smali` | maintainer-direct blocklist updates DISABLED (broke k9d content-hash invariant); f9/cv2/lj3 stock | PASS (byte-proven stock) | N/A — not in the build |

**Patch interactions to test explicitly on device:**

- PT.1 + PT.3 together (both edit `bo3.smali`) — the v14 fix makes them
  verifier-safe individually AND in combination (miniverify PASS on the
  combined output). Runtime: confirm both rows are absent in the same build.
- P1 (skip onboarding) + the notification/default-browser defaults — P1
  short-circuits the onboarding state machine; confirm the defaults still
  apply on a fresh install (they are written in the SettingsManager ctor,
  which runs regardless of the onboarding path).
- PA.1 (entitlement gate) + PV.1 (VPN locations) — both rely on
  entitlement/purchase state; confirm the unlock does not interfere with the
  free VPN location list.
- PV.4 (`p12.n() → null`) — kills a feature provider used by
  rewards/minipay plumbing; confirm no NPE surfaces in a menu the provider
  would have populated.

---

## 2. Test environment to record

| Field | Value |
|---|---|
| Opera version | 104.0.5262.91143 (Beta) |
| Android version | (record `adb shell getprop ro.build.version.release` + `sdk`) |
| Device / emulator | (record model + ABI; note ARM vs x86) |
| Patch bundle version | v14 (40 enabled / 4 disabled) |
| Selected patches | all 40 enabled (AB.1–AB.4 disabled by the registry) |
| Install profile | in-place over v9–v13 (same cert) AND fresh install (`pm clear` after install) — test both (N3 risk: upgrade over a crashed v11/v12 inherits unknown /data) |

---

## 3. Device test procedure

```bash
# 0. Pre-flight
adb devices
adb shell getprop ro.build.version.sdk                    # expect >= 29
adb shell dumpsys package com.opera.browser.beta | grep -E "versionName|lastUpdateTime"

# 1. Install (in-place over v13; same cert -> -r). For fresh-install profile,
#    follow with: adb shell pm clear com.opera.browser.beta
adb install -r OperaBeta-104.0.5262.91143-custom-v14-universal.apk

# 2. Launch + capture (v11/v12/v13 died ~5-10s; v14 is verifier-clean)
adb logcat -c
adb shell monkey -p com.opera.browser.beta -c android.intent.category.LAUNCHER 1
sleep 30
adb logcat -b crash -d > v14-crash.log
adb logcat -d > v14-full.log
adb logcat -d | grep -iE "FATAL|AndroidRuntime|VerifyError|bo3|Lazy" > v14-main.log
# NOTE: the VogelkopDiag self-reporting log (vogelkop-diag.log) and the
# VogelkopDiag logcat tag exist only on Track-A (Morphe bundle) builds that
# include the Startup diagnostics patch. The v14 custom APK is Track B and
# does NOT carry that extension, so capture the full logcat instead.

# 3. Play Protect (Play Store UI): avatar -> Play Protect -> Scan now.
#    Expect "No harmful apps found"; re-check after 24-48h.

# 4. Offline first-launch: force-stop, airplane mode on, relaunch,
#    expect start page + no crash, airplane mode off.

# 5. Updater soak: leave installed >= 48h (list TTL = 1 day), re-run step 2,
#    confirm no FATAL and lists still function; record adblock %.

# 6. Rollback if needed:
adb install -r -d OperaBeta-104.0.5262.91143-custom-v10-universal.apk
#   (sha256 44a70d1c4f4c0c0bc7399f3e2f1cb6bc1536413e723f8b7377e913c808829ecd)
```

---

## 4. Per-feature pass/fail criteria

For each row in §1 marked Runtime PENDING, record PASS / FAIL / N-A with a
screenshot or log excerpt. A feature counts as PASS only when its intended
*behavior* is observed — not merely when the corresponding menu entry
disappears (a menu entry can vanish because the whole screen crashed, which
is a FAIL). Specifically:

- **Startup**: the app stays up past 30 s, reaches the start page, and
  survives a relaunch. Any `FATAL` / `VerifyError` in logcat = FAIL.
- **Normal navigation**: open the main menu, Settings, the start page, and at
  least one web page; confirm no screen is blank/crashed and no uncaught
  exception appears in logcat during navigation. A missing menu row that is
  *intended* to be removed (Rewards, eSIM, default-browser) is PASS; a missing
  row that should be present, or a blank screen, is FAIL.
- **Rewards**: the main menu has no Rewards row AND the menu is otherwise
  intact (not a blank/crashed screen).
- **Premium icons & wallpapers**: at least one previously-locked icon and
  one previously-locked wallpaper can be selected without a points prompt.
- **eSIM**: no eSIM entry in the main menu AND no eSIM notification channel
  fires.
- **Default-browser notices**: no "Set Opera as default" row at the top of
  Settings AND the first-run default-browser prompt did not appear.
- **Trending searches**: Search settings → General suggestions shows
  trending OFF by default.
- **Premium VPN locations**: the VPN server list contains only
  Optimal/America/Asia/Europe (no premium cities), and the free VPN
  connects.

---

## 5. Rollback and known open items

- **Rollback:** v10 (sha256 `44a70d1c…29ecd`) is the last device-proven
  floor. `adb install -r -d <v10.apk>`.
- **Do NOT install v13** — it carries the same broken `bo3` as v11/v12
  (miniverify-convicted unbootable; never device-tested).
- **Known open items (unchanged from v12/v13, see `PATCH-NOTES-v14.md`):**
  1. VPN padlocked rows ("Auto connect", "VPN protocol") — free backend
     behavior needs on-device confirmation.
  2. News-section banner ads — not yet patched.
  3. Custom blocklist management UI — not yet surfaced.
  4. MiniPay full component strip — menu row + provider removed; full strip
     pending.
  5. Optional strips (news / live scores) — flags scaffolded, modules not
     written.
  6. Maintainer-direct blocklist updates — disabled since v13; the v14+
     redesign must respect the k9d content-hash invariant (see
     `updater-hardening-spec.md`).
