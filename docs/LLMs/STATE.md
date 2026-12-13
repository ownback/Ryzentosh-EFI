# STATE: Ryzentosh-EFI

## 2026-12-13 — B1: RyzentoshCPUPM PlugIn, pinned build (PR #43)

- `feat/14-cpu-pm-plugin`: one `Kernel/Add` entry added directly after RyzentoshCPUMCEBlock (idx 8):
  `RyzentoshCPU.kext/Contents/PlugIns/RyzentoshCPUPM.kext`, `Contents/MacOS/RyzentoshCPUPM`, 25.0.0-25.99.99, enabled.
  `EFI/OC/config.plist` is the only config. Paired with Ryzentosh-CPU#10 (refs Ryzentosh#14).
- The binary is pinned: `EFI/BINARIES.sha256` now lists six RyzentoshCPU files (the PM PlugIn's Info.plist and binary are new;
  the main and MCEBlock binaries changed) and `KEXTS.md` row 8a names the source, Ryzentosh-CPU merged main
  `9ab1fe6a8fe13255cff83fd3e26ab81f9c70ae72` (PR #10, untagged).
- Reproduction (2026-12-13, bench): a plain `make kext && make package` in `/tmp/rcpu-r5` (Apple clang 21.0.0
  clang-2100.1.1.101, SDK 26.5) matched the tested build byte for byte. PM binary sha256 `6e9fd3bf…f770`, PM LC_UUID
  `4BEF1065-6C26-39A9-9C66-FE30CD1ECC34`, kext tree `0e64d443…46cf`, `RyzentoshCPU-0.1.0.zip` `d0ee1b71…90ca` (full hashes in
  `KEXTS.md`). LC_UUID depends on the build directory (the Makefile debug-prefix-map misses `/private/tmp`; ownback/Ryzentosh#99),
  so the directory is part of the recipe.
- Result of the CPU#10 test: C2 shows no regression against a matched hlt (mean 28.44 W vs 28.7 W, early boot), and there is
  **no idle-power saving** on this board. The PlugIn ships for parity. S3 with B1 is untested (ownback/Ryzentosh#98).
- Staging (2026-12-13): staged on the internal disk under this PR's lock with the dev `postrc` profile (sha_tree `8e680c09…`).
  One OpenCore hang at 15:45Z on a warm reboot after a macOS shutdown stall: a 3-line log ending at "Missing compatible GOP",
  before kext injection. The same tree booted cleanly at 16:02Z: RyzentoshCPUPM `CStatesRegistered` = Yes, C2 io 0x414,
  C3 io 0x415.
- Release-security boot (2026-12-13): B1 staged with the `rc` overlay (SIP on, csr 00000000; SecureBootModel Default;
  sha_tree `529a1a5999a6…`) booted at 16:25Z on the dev install: booted_from internal, no flags or panics,
  com.ryzentosh.cpu, .mceblock and .pm loaded, `CStatesRegistered` = Yes, and the OpenCore log reaches EXITBS. The internal EFI
  was then restaged to the dev `postrc` B1 tree (sha_tree `8e680c09…`, the tree that booted cleanly at 16:02Z), and the EFI
  lock is released.
- Ship decision (owner, option B, https://github.com/ownback/Ryzentosh-EFI/pull/43#issuecomment-7675861279): B1 ships
  **without a USB promotion**. The daily install keeps the old USB tree and has no B1. The `tools/efi-stage --promote` dry run
  had refused, because promoting is the first daily migration to the whole hygiene tree (SIP and SecureBootModel change,
  VermilionAudio and others dropped); that migration is ownback/Ryzentosh#100.
- Open tests besides S3 (#98): rollback drill C6, driver latency-limit C3 and panic-in-C3 C9, all deferred to
  ownback/Ryzentosh#91; the 12 h soak C5 and the 30 min audio half of C10 were cancelled by the owner (2026-12-12, no
  benchmark over 5 min).
- Rollback: set the entry's `Enabled` to false (ADR-0002 section 9). This is **undrilled** (C6 not run).
- Next: ownback/Ryzentosh#100 (first daily migration and promotion), ownback/Ryzentosh#99 (build-directory-independent
  LC_UUID), and the deferred CPU tests in ownback/Ryzentosh#91.

## 2026-12-09 — Workflow policy sync

- Instruction files now follow the central ADR-0007 workflow: this component thread is led by a Project Architect; implementation, testing, and independent review are delegated as scoped roles.
- Human issues stay in this component repository. AI-discovered cross-project issues are tracked in `ownback/Ryzentosh` and target this component.
- Driver plans requiring Apple behavior/interface knowledge need a reverse-engineering report before planning; fresh PR threads use concise handoffs.
- No product code, issue, PR, or hardware state was changed in this policy sync. Earlier state below is preserved as the component status snapshot.

Updated: 2026-12-07 ~21:30Z by the Project Lead (AMD_Vanilla desk check; claude-opus-5-5 / high).

Updated: 2026-12-07 ~20:10Z by the Project Lead (release 0.1 EFI merged; claude-opus-5-5 / high).

## Phase
**2026-12-07 ~21:30Z AMD_Vanilla desk check (Orchestrator, from Ryzentosh#15), `docs/LLMs/re/amd-vanilla-penryn-pat.md`.**
PENRYN (upstream 14) **applies**: the trailing space in its Base is real, but OpenCore's XML parser strips trailing
whitespace. Find matches once at `_cpuid_set_info+0x1248` in the KDK kernel (UUID = booted), and live `hw.cpufamily` =
0x78ea4fbc. No change. PAT (upstream 23) **enabled and applies** (2 sites): fixed PAT 0x0007010600070106 turns XNU's WC
(PA6) into UC- and WT into WC. Keep it for 0.1. GPU phase: read the firmware PAT from Linux, then disable 23 or write
0x0001040600070406, and measure. The OC file log on the ESP is cut at about 100 lines (no kernel-patcher lines). The lock
was taken twice for a read-only log grep and released. EFI otherwise idle until the CPU phase-2 candidate.

**2026-12-07 ~20:10Z RELEASE EFI 0.1.0-alpha MERGED: #37 squash `cacd04d` on main** (tree 7d282c60…, EFI/OC/config.plist
= the release config, sha256 2a03d962…; Orchestrator verified). `inputs.efi_commit` = cacd04d. Closed with comments,
branches kept: #29, #31–#36 (KEPT, superseded by #37), #30 and #19 (folded into #37), #25 (superseded; the dev install is
`overlay.py apply postrc`). Open: #27, #28 (GPU rungs, parked; GPU Lead's call), #22 (test-install runbook). The bench
is the dev install on postrc (staged 425f0c29). Owner: publish OK given; CPU work next, then GPU. Next for EFI: nothing
blocking; the release-manager builds the zip from cacd04d. Future candidates start from main + `overlay.py`.

**2026-12-07 ~19:55Z RC PASSED; release EFI ready to merge. Lock released; the bench is the dev install on postrc
(425f0c29, boot 18:47:48Z, csr 030a0000, policy %00, all checks fine).** Soak 12h27 on rc (29 samples clean); reltest:
rc-rel-nowifi cold boot + Recovery under SB, fetch-wireless rebuilt rc-rel byte for byte, staged 5368108a, booted fine.
Untested: BOOTx64 stick boot, efibootmgr, HFS+ installer (in the limitations). Results in release/README §5 + CHANGELOG +
the #37 comment. Merge plan sent to the Orchestrator: only #37 (squash into main; it contains #25/#29/#31–#36 and folds
#30 and #19), efi_commit = the squash commit, its tree = release/0.1-rc's head tree. Then close #30/#19 (folded) and
#29, #31–#36 (KEPT, superseded by #37); #25 (dev EFI) also lands through #37; #27/#28 (GPU, parked) and #22 stay open.

**2026-12-07 ~19:35Z SOAK DONE, ended early by the owner at T+12h27 (18:28Z), every sample clean (boottime constant, no
reports/panics, WindowServer pid constant, Wi-Fi/BT/usbmap/CPU ok). Post-soak session running; the Orchestrator holds the
lock.** It staged `temp/rc-rel-nowifi` (rc-rel minus both MtkWireless kexts; live 39e89156, OC.prev rc-a df00102e) for
the reltest boot; `fetch-wireless.py --download` rebuilds rc-rel byte for byte (ff7646b9 → staged 5368108a). **postrc
synced and dry-run (no lock, ESP mount left as the Orchestrator had it): ocvalidate OK, staged 425f0c29…** (config
a0ac6014…; vs staged rc exactly SecureBootModel Disabled + csr 030a0000; 10/10 kexts, MtkWireless back). Next: the
Orchestrator's final numbers → soak + reltest result comment on #37 (state the real soak length, 12h27); close #30/#19.

**2026-12-07 ~06:2xZ RC SOAK RUNNING: T0 = 06:00:54Z, `rc-a` staged df00102e (OC.prev #32 5e137708). The Orchestrator
holds the EFI lock with #37 for the whole soak: no dry runs, not even read-only staging, until it releases.** Sampler
`tools/soak/rc-soak.sh` (loop 1800) on the bench. Order changed (Orchestrator): reltest + the owner's reboot items move to
after T+24h: restart → shutdown → cold boot (on rc) → reltest (`temp/rc-rel`, staged 5368108a) → postrc. release/README §5
and the #37 body updated. `temp/rc-postrc` packaged on the Dell (package 1f7578f0…, config 32807c85…, `check postrc`
PASS; vs rc only csr 030a0000 + SecureBootModel Disabled); not synced to the bench yet, no dry run until the lock is free.
RyzentoshPlatform is codeless, so kmutil lists 9 third-party kexts (soak list fixed). Licences (release-manager,
Ryzentosh#12 LICENSES.md = source of truth; 4fd5adf): NVMeFix GPL-2.0 in effect (+ source archive), APSL files in
Lilu/VirtualSMC, MtkWireless out of the zip with a user-run fetch-wireless.py (Orchestrator default). Next: after T+24h sync and dry-run
postrc, send its staged hash; close #30 and #19.

**2026-12-07 ~06:58Z RC #37 ready for the bench.** Fable "ready after small fixes", all applied in 1ef91f3: the soak
clock runs on one `rc` boot, the reboot items go before T0 / after T+24h; new `reltest` overlay (release bytes +
Timeout 0) for one owner-attended boot (HFS+ installer, boot screen, Recovery under SB, desktop time); overlay.py
type-strict, `check release`, src==dst refused; licences: MediaTek firmware in MtkWireless has no stated licence
(release-manager blocker), GPL-2.0 source archives as assets. Package `temp/rc-rel` (Dell + bench) sha_tree ff7646b9…,
reltest config 865fe817…. Dry run 06:56Z (lock with #37, released): ocvalidate OK, `~ config.plist` only, **staged
5368108a…** (live vs staged = the release keys + Timeout 5→0). Order for the Orchestrator: stage reltest (owner
items) → stage rc (df00102e…) = T0 → 24 h → restart/shutdown/cold boot → postrc. Rollback from rc goes to reltest
(one step), so the soak revert is a restage of bootargs-c (5e137708). Next: after the soak, postrc package for the
dev install; close #30 and #19.

**2026-12-07 ~05:55Z #32 KEPT (live 5e137708; first non-verbose boot fine). RC #37 built (`release/0.1-rc`, worktree
`../rc-0.1`, on #32; newest).** `EFI/OC/config.plist` is now the RELEASE config (#32 + InstanceIdentifier '', ScanPolicy
0, AllowSetDefault true, AppleDebug false, Target 0, prev-lang:kbd out of Add/Delete; sha256 2a03d962…; ocvalidate clean).
`release/overlay.py` generates `rc` (RZTEST, 0x80103, AllowSetDefault false, AppleDebug true, Target 67) and `postrc`
(+ csr 030a0000 + SecureBootModel Disabled) and checks the diff. #19 folded in (acpi/*.dsl gone), release/ from #30
updated (licences after the kept steps, split decisions, soak plan unattended vs owner, known limitations). Package
`temp/rc-a` (Dell + bench) sha_tree 1edbb245…, RC config bf70c725…. Dry run 05:47Z (lock with #37, released): ocvalidate
OK, `~ config.plist` only (prev-lang:kbd), **staged df00102e…**. Fable short pass running. Next: Fable → send the
Orchestrator the staged hash and the soak lists; after the soak: postrc overlay for the dev install, close #30/#19.

**2026-12-07 05:40Z #36 3c KEPT (boot 05:29:25Z, live 08dac14a: csr 0, AppleSecureBootPolicy %01, HardwareModel j160ap,
aux KC unchanged, all kexts load). #32 boot-args rebuilt on 3c (newest).** `feat/release-bootargs` force-pushed onto
`feat/sip-v0.1` (head f54e490; the old 7c68c825 was never staged), worktree `../bootargs-v0.1`, PR base retargeted.
boot-args → `pci=0x8000000`, nothing else (plistlib). config b2193c5c…, package `temp/bootargs-c` (Dell + bench),
sha_tree 90558c33…. Dry run 05:34Z (lock with #32, released): ocvalidate OK, `~ config.plist` only, **staged 5e137708…**.
Fable "ready after small fixes" (docs/PR body; da8fb6f, #30 4623ebf; e1-check EXPECTED_BOOTARGS pinned + env
override). Sent to the Orchestrator 05:45Z (first non-verbose boot: black-screen-vs-hang rule in the PR). Next: after
#32 passes, build the RC tree
(release config #30 + overlay: RZTEST, ScanPolicy 0x80103, AllowSetDefault false; csr 0 + SecureBootModel Default kept
for the RC). After the RC the dev overlay goes to csr 0x0A03 + SecureBootModel Disabled (Orchestrator). The Recovery
boot under Secure Boot goes into the owner's RC checklist.

**2026-12-07 ~06:20 3c candidate #36 (`feat/sip-v0.1`, worktree `../sip-v0.1`, on USB #35; newest).** csr-active-config
030a0000 → 00000000 and SecureBootModel Disabled → Default (j160); nothing else (plistlib). config 397694bf…, package
`temp/sip-a` (Dell; bench sync pending: the bench was unreachable at ~06:15, likely the USB staging reboot), sha_tree
327b36b3…. Read-only pre-checks: `boot.efi.j160ap.im4m` on the dev Preboot (all j-models), `AppleSecureBootPolicy` reads
%00 today. Risks: kext linking under Secure Boot (Wi-Fi/IO80211Family first); with csr 0 `debug=0x100` no longer holds a
panic on screen (no evidence: EFI#6); the bench's aux-KC `kext install` path needs a csr bit, so the bench overlay needs
an Orchestrator decision. **#35 USB KEPT** (boot 05:04:05Z, live 62bdd36c; verify-live ok; 5 devices enumerate; per-port stick moves → RC
checklist, #30 fba7871). **Orchestrator decisions:** test #36 as shipped (csr 0 + Default); the RC runs SIP on; after the
RC the bench overlay returns to csr 0x0A03; panic invisibility under csr 0 accepted. **Dry run 05:26Z** (lock with #36,
released): ocvalidate OK, diff `~ config.plist` only, **staged 08dac14a…**. Fable "ready after small fixes"; its read-only
pre-checks done: dev root sealed snapshot (Sealed: Yes), aux KC = Apple HighPoint only, sha256 119bfd4b… (re-hash after
the boot and the rollback), known-good stick 43/43 vs its own manifest (MtkWireless 1.1.3 since E-WiFi2; config csr
030a0000 in Delete), tooling read-only. Stricter exit checks in #36 (policy exactly %01, HardwareModel j160ap, OC log
lines, abort on %00). Sent to the Orchestrator. Open (theirs): post-RC overlay probably needs SecureBootModel Disabled
too. Next: #32 rebuild on whatever 3c leaves, then the RC.

**2026-12-07 ~06:05 #34 CPU KEPT (live 90a53a8b, boot 04:55:58Z; P0–P4 PASS, P5 load thresholds = calibration, CPU
Lead checking; AppleACPICPU on 24 nodes now published by AppleACPIPlatform). USB candidate #35 ready for the bench (newest).**
`feat/usb-v0.1` (worktree `../usb-v0.1`) on #34. Ryzentosh-PLATFORM tag v0.1.0-rc1 = 40be0e72; `tools/build.sh` here
reproduces zip 0a370fc7… / Info.plist 5fb24f41…. Kernel/Add: USBToolBox + UTBMap out, RyzentoshPlatform (codeless) in
UTBMap's slot; UTBMap leaves git; BINARIES 25. Package `temp/usb-a`, config 3eeaadb8…, sha_tree 0756ac45…. Dry run
06:01 (lock taken with #35 and released): ocvalidate OK, diff +1/−3/~config, **staged 62bdd36c…**, staged
SystemProductName MacPro7,1 (cross-check OK). Fable "ready after small fixes" (docs, applied 07b3ed4). Behaviour changes
to watch: XH00 companion pairing 6↔1/10↔5, RHUB nodes stay. Sent to the Orchestrator. Next: 3c SIP/SecureBootModel
(check `boot.efi.j160.im4m` on the dev Preboot read-only first) → #32 boot-args → RC.

**2026-12-07 ~03:20 CPU candidate #34 (`feat/cpu-v0.1`, newest).** The Orchestrator swapped the order: CPU before USB,
and USB rebases onto CPU once the PLATFORM tag exists. RyzentoshCPU v0.1.0-rc1 (Ryzentosh-CPU tag 9ccab28c, zip
b050e5a3…, built on the bench with `make package`; copy in bench `temp/cpu-rc1/`). It's built on hygiene (live b5ba07d2):
Kernel/Add A `RyzentoshCPU.kext` + B its PlugIn `RyzentoshCPUMCEBlock.kext` (25.0.0–25.99.99) in place of SMCProcessorAMD +
AppleMCEReporterDisabler. BINARIES 26 lines, KEXTS row 8a. Package `temp/cpu-a` (Dell + bench), config 2c56ae2a…,
sha_tree 43d1986e…. Real dry run 03:14 (lock taken with #34 and released, ESP mounted and unmounted): ocvalidate OK,
patches identical, diff +4/−3/~config, staged sha_tree 90a53a8b… (dir `20261207-031442-2122`). plistlib live vs staged:
only those Kernel/Add entries changed; identity etc. identical; MacPro7,1. No accept-issues needed. Fable short pass
"ready" (docs fixes applied; asks the Orchestrator to also check AppleACPICPU on all 24 CPU nodes). Next: report package, candidate/staged sha_tree and plistlib summary to the Orchestrator. The CPU Lead
sends the P1–P8 script to the Orchestrator. Release zip must carry RyzentoshCPU's LICENSE/NOTICE + Lilu/VirtualSMC licences.

**2026-12-07 release 0.1.0-alpha (control plane `docs/LLMs/RELEASE-0.1.md`, 3f009e8):** the EFI Lead owns the release EFI.
Bench order: 1C-b (GPU, then parked) → E-1 → USB → NVMe + boot-args → RyzentoshCPU v0.1 → RC (24 h soak). One draft
PR per candidate, never merged; each builds on d079c0c or the previous passed candidate; dry run + Fable + accept-issues
line each; the Orchestrator runs the bench and the lock.

**E-1 candidate (`feat/e1-sse-removal`, revert target d079c0c = live 763f63cb…):** dev EFI minus RyzentoshSSE
(`Kernel/Add` 13 → 12, its two pinned binaries out; nothing else). config sha256 d95984d2…b324; package `temp/e1-sse`
(also on the bench), 32 files, sha_tree e43d69bb…0224; real dry run: `- RyzentoshSSE ×2`, `~ config.plist`, E3 only,
staged sha_tree cdbb9206…f8c6. Evidence + checker: `tests/release/e1/` (PLATFORM#4 test plan, P1–P5 + verdict).
PR #29 (draft). Fable "ready after small fixes" (scripts only; applied). Bench format check found `/usr/bin/log` logging
its own predicate (false ABORT in any unscoped `eventMessage CONTAINS` query; fixed here, PLATFORM Lead told). Baseline
run on d079c0c is a staging precondition. Reported to the Orchestrator.

**E-1 staged by the Orchestrator 2026-12-07 ~01:08Z** (baseline on d079c0c PASS; live cdbb9206 = dry run; OC.prev =
763f63cb). **Result: KEPT as the new dev baseline (cdbb9206)**: e1-check PASS WITH COST (passd one 30 s burst,
60 lines/29.6 s; cold PassKit 20.7 s, warm 0.002 s, `false` as before; no crashes), PLATFORM e1-sse.sh INCONCLUSIVE
(no human at the screen). Human UI check moved to the RC soak checklist (#30). Result posted on #29; PLATFORM Lead
asked to post on PLATFORM#4. OC.prev 763f63cb stays the rollback target until the next stage. GPU 1C-b deferred
(GPU parked), #28 stays as the record. Next EFI stage: USB (when PLATFORM rc1 is tagged) or #31; dry runs then.
**Step order after the Orchestrator's decisions + Fable (two candidates, panics visible):** USB → #31 NVMe built-in
(`feat/nvme-builtin`, config e046ea85…, checker fixed 23743ab) → #33 hygiene (`feat/release-hygiene`:
ResizeAppleGpuBars 0, AMFIPass out, OpenHfsPlus in (OpenCorePkg 1.0.8 zip, ebc5d139…), `ipc_control_port_options` +
`phxdebug` out; config 9c91be7c…, sha_tree 607f4704…; Fable "ready after small fixes": exit test + stale docs fixed 902daad, EFI bytes unchanged; dry run at the next EFI turn) → RyzentoshCPU → 3c SIP 0 + SecureBootModel
Default (plan in `release/README.md` §5) → #32 boot-args (`-v keepsyms debug` out; rebuilt then) → RC.
Closed #16/#21 (Orchestrator).
**#31 NVMe and #33 hygiene: both KEPT (Orchestrator, 2026-12-07 ~02:0xZ).** Live = hygiene, staged sha_tree b5ba07d2
(package 607f4704, config 9c91be7c); OC.prev = e088b613 (NVMe). #31: P1–P4, P6 PASS (Internal, IOPolledInterface).
#33: BAR 0x10 1 GB → 256 MB, same base 0xC80000000; BAR 0x18 → 2 MB; ocvalidate clean; AMFIPass gone, 0 AMFI denials;
Electron app fine. **This GPU-neutral setup can't sleep:** `.Display_boot` (IONDRV, firmware framebuffer) is a system sleep
preventer on every boot, so every 0.1 sleep/wake check is N/A, not FAIL (nvme-check P5 does that now, tested on the bench).
Next: USB and CPU, both built on the hygiene tree.
(The WIP CPU prep note is superseded by the #34 paragraph at the top.) E-1 hang query fixed (matched "change").

**Release skeleton (`release/0.1-skeleton`, worktree `../release-0.1`):** `release/README.md` (release config vs bench
overlay, licence blockers HfsPlus.efi / AMFIPass / USBToolBox, manifest, open decisions E3/SIP/debug) and
`release/prepare-config.py` (user-run AMD_Vanilla + identity inject; tested on the bench = efi-stage's output).
**Stale PRs closed 2026-12-07:** #10, #20 (rejected Wi-Fi candidates), #18 (superseded by #25), #24, #26 (GPU records,
results commented). Left open: #16, #21 (E-WiFi3 alternatives, no result recorded: Orchestrator to confirm), #19
(ACPI provenance, fold into RC), #22 (runbook), #25 (base of #29), #27/#28 (GPU records; #28 runs tonight).
**Next:** NVMe built-in path confirmed on the bench (`PciRoot(0x0)/Pci(0x1,0x2)/Pci(0x0,0x0)` = 1987:5026 at 4:0:0);
`pci=0x8000000` justified (10-bit tags on GPP7 silence MT7922 + I225-V; AMD_Vanilla's patch alone didn't hold on
26.7.1); AMFIPass must go with `ipc_control_port_options=0` (closed licence). USB waits for PLATFORM v0.1.0-rc1.

**2026-12-06 dev EFI (PR #25, `feat/dev-efi`, head 7a31963):** the permanent internal `EFI/OC` for the Ryzentosh-Test dev
installation (owner approved RB-TEST-INSTALL O1; USB = daily, internal = dev). C′ (d802e4f, = live internal tree, verified
read-only) minus the three Vermilion kexts; `AllowSetDefault` false; `InstanceIdentifier` RZTEST (+ the Orchestrator's
`RZTEST:Disabled` file next to the daily boot.efi); autostart without the shared default: `ScanPolicy` 0x80103,
`HideAuxiliary` true, `Timeout` 5 (OpenCore 1.0.8 source checked, RB §3). Package `temp/dev-efi`, sha_tree
`f1ca76dc…53bc53`. Not staged; the Orchestrator stages it once with the lock. Supersedes #18 as the internal tree. Review:
claude-fable-5-2 / high with PR #22.

E-WiFi2 (#12): MtkWireless 1.1.1 → 1.1.3 (Wi-Fi + BT). Branch `feat/12-mtkwireless-1.1.3`. Binaries only; `config.plist`
is unchanged. Hardware test passed; the soak is running.

## Done
- **E1 (#4):** the live `EFI/OC` is imported as dotfiles.
  - `config.plist` has identity placeholders and no AMD_Vanilla patches; `kernel-patches.json` pins them and
    `tools/efi-stage` injects them.
  - The SSDTs (+ `.dsl`) and the UTBMap USB map are in git. The 36 binaries are pinned in `EFI/BINARIES.sha256`, and
    `docs/LLMs/KEXTS.md` covers every one of them plus the boot-args. All boot-args are kept (`debug=0x100` until #6).
  - **Accepted without a test boot** (owner rule "Test reboots": reboot only when boot-relevant bytes change). The
    Orchestrator staged with `--apply` on 2026-11-27 20:17 onto the internal `EFI/OC`.
    - The staged `config.plist` sha256 equals the previous live one; `Kernel/Patch` is identical to live; 36/36 binaries match.
    - The only tree difference restored `MtkWirelessBT.kext/Contents/Resources/google-libsbc-LICENSE.txt`, which the live
      tree had lost to a FAT fsck.
    - The USB known-good is boot-tested: boot-20261127-201549 is clean.
- **RB-0003a/b (#1, #2, PR #8):** findings are in `docs/LLMs/re/`.

## Key findings to act on
- **The live root node has `board-ix` and no `board-id`.** By OpenCore's source the AGDP patch can't apply (AGDP is in the SystemKC), so what renames the property is open. The existing RELEASE log shows no failure for patch 25, which argues against "no-op". The patch is treated as load-bearing until E-AGDP (one confounded observation). X86PlatformPlugin runs with the `Placeholder` profile. **Restoring `board-id` risks AppleIntelMCEReporter loading on AMD** (by its matching dictionaries, AppleMCEReporterDisabler doesn't block it). E1 is a byte-identical round trip with patch 25 untouched. E-AGDP (step 0 + step 1, RB-0003a §1) runs after E1 is promoted.
- Nothing publishes a T2 device. Orchestrator decisions (2026-11-27): RyzentoshSSE is a workaround (a stand-in under Apple's class name), to be replaced under ownback/Ryzentosh-PLATFORM#4 and then removed in its own EFI PR. VirtualSMC is allowed if every key is backed by real hardware state or absent. E1 leaves the AGDP patch untouched; the test boots are queued as E-AGDP after E1.

## End-state layout (owner decision 2026-11-27; docs only, nothing that boots changed)
- One Ryzentosh repo ships one kext, named after the repo. `Kexts/` ends up as Lilu, VirtualSMC, RyzentoshCPU,
  RyzentoshPlatform, RyzentoshWireless and RyzentoshGPU. The mapping per file is the KEXTS.md "Replaced by" column.
  - Ryzentosh-dGPU is renamed Ryzentosh-GPU (RyzentoshGPU.kext: RX 7900 XTX + Raphael iGPU); Ryzentosh-iGPU is archived.
  - Ryzentosh-AIR is merged into Ryzentosh-WIRELESS and archived (RyzentoshWireless.kext: Wi-Fi, BT, AWDL/Continuity and
    the bluetoothd patch, the one named essential workaround; GPL-3.0-only).
  - RyzentoshCPU absorbs AppleMCEReporterDisabler and the Hypervisor backend; RyzentoshPlatform absorbs NVMeFix, the USB
    map and RestrictEvents' jobs.
- The SSDTs come from Ryzentosh-ACPI (MIT, one SSDT per purpose). `EFI/OC/ACPI/*.aml` is byte-identical to the v0.1.0
  release assets (da5bf6ea…, f651e3f7…; the Orchestrator hashed the live ESP too). `acpi/*.dsl` stays as a reference copy.
- The Root Orchestrator files issues only in ownback/Ryzentosh. Issues, comments and PR notes in this repo are the
  Lead's job.

## In flight
- **E-WiFi2 (#12):** the candidate is at `temp/ewifi2-candidate/EFI/OC` (recipe beside it). Four files change, the
  MtkWirelessWifi/MtkWirelessBT executables and Info.plists; the libsbc license texts are unchanged.
  - The Info.plists are unchanged apart from the version, so the `Kernel/Add` entries stay. `amtk_awdl_offchan=0` stays:
    1.1.3 still reads it, and `idle_gap` is moot with it.
  - Test: the PR #10 structure with the step-0 baseline from #10, plus Bluetooth and a 30-min ping hold. Anything worse
    than the baseline means roll back.
  - PR #13. Review (claude-fable-5-2/medium): APPROVE; its should-fixes are applied (numeric dropout and reset-loop
    criteria, BT controller check). Known limit: the AP is on DFS ch 52, so with `offchan=0` AWDL likely has no usable window.
  - **Staged** by the Orchestrator from b1bb57b; it holds the EFI lock. The owner reboots once every agent has stopped.
  - The DFS/AWDL follow-up is ownback/Ryzentosh-WIRELESS#1.
  - **Hardware test PASS vs step 0** (boot 21:33): 97.9/50.7 Mbps (vs 94.5/42.5), 30-min ping 0/1800 lost, no reset
    counters. The rest is the same as the baseline, except responsiveness 308 vs 418 RPM (one sample, recheck in soak).
  - **Soak running:** ≥ 24 h, 3 cold + 3 warm boots, each with F8 → internal (the BIOS boots the USB); a boot report for each.

## E-WiFi (#9): tried and rejected, 2026-11-27
- AirportMtkWlan 2.3.3 (Arxusion v2.3.3-awdl-beta1, Tahoe AWDL beta) in place of MtkWirelessWifi 1.1.1; draft PR #10 is
  kept for reference.
- Boot `boot-20261127-210900` (internal) was clean. Compared with the step-0 baseline on the old driver:
  - Universal Clipboard Mac → iPhone was lost.
  - Uplink 42.5 → 36.3 Mbps, responsiveness 418 → 245 RPM, Tx rate 867 → 432 Mbps.
  - Everything else was the same.
- By the PR's rule (worse than baseline → no merge), the Orchestrator rolled back to E1 at once. `EFI/OC.bad` holds the
  failed tree. Details: KEXTS.md "Tried and rejected".

## Blockers
None. (The KDK 25G241 would let RB-0003a's open items trace the kext code paths.)

## Follow-ups (not in this PR)
- `config.plist` top-level `#comment` with an SPDX line (changes the loaded file, so it needs its own change).
- CI privacy scan: check `ROM` too, and drop `|| true` on the plist lint (`.github/workflows/ci.yml`).
- The skill symlinks (`.agents/skills/ryzentosh`, `.claude/skills/ryzentosh`, `.claude/agents`) are relative and break
  in worktrees outside `~/Projects/Ryzentosh/` (control-plane `link-shared.sh`).
