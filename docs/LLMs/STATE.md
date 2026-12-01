# STATE: Ryzentosh-EFI

Updated: 2026-12-01 by the Project Lead for #15 (claude-opus-5-5 / high).

## Phase
E-WiFi3 (#15, part of ownback/Ryzentosh#2). Live and USB known-good: main b2b2252 (MtkWireless 1.1.3). Nothing staged.

## E-WiFi3 (in flight)
- **B7 (this branch, feat/ewifi3-b7):** official Arxusion v2.3.7-awdl-beta1 (a7c325fc, contains PR #42 + #44): AirportMtkBtPatcher →
  AirportMtkBtFw → AirportMtkWlan; MtkWirelessWifi, MtkWirelessBT, BlueToolFixup removed; `amtk_awdl_offchan=0` removed;
  `bt_pcie_srs=1 bt-transport-override=0` added (test-only). Build review: GO with conditions (WIRELESS RB-W2 §13). Package review (Fable,
  980fd22): APPROVE for staging and one supervised boot, not for adoption (the all-device USB hook is reject-level for shipped
  code). The owner accepted the panic risk (Orchestrator, 2026-12-01). PR #20.
- **W7 (feat/ewifi3-w7):** v2.3.7 Wi-Fi only, today's Bluetooth kexts. Second choice, if B7's Bluetooth fails. PR #21, 826569c:
  Fable APPROVE as the fallback boot; its docs need updating before a merge.
- **C′ (PR #18, d802e4f):** MtkWireless 1.1.3 without `amtk_awdl_offchan=0`, for the AP on ch 52.
- Superseded: B (PR #16, e90b048, PR #44 build). Dry run only: D (feat/ewifi3-D, 72beb92, NO-GO). Package 1 (b43df9c).
- Order: T1 (1.1.3, AP on ch 44) → B7 on ch 44 → W7 only if B7's BT fails.
- Evidence: all imports resolve against 25G241 (one undeclared, `_thread_call_cancel_wait`, as in 2.3.3); 8 AWDL vtable slots and
  the terminator match; AWDL is never allowed on a DFS channel; bluetoothd patterns checked against CodeDirectory page hashes (the
  running kexts patch 7 bluetoothd pages and 1 BlueTool page, so plain reads aren't trustworthy).
- 1.1.3 baseline on ch 52: 98.8 / 45.5 Mbps and 377 RPM (medians; uplink 42.4-51.1), in control-plane
  `logs-local/ewifi3/baseline-ch52/`. Thresholds are 90 % of the owner's same-session baseline.
- The internal ESP's `OC` and `OC.prev` hold `FSCK0000.000` instead of MtkWirelessBT's google-libsbc-LICENSE.txt (same bytes); verify
  hashes after staging.
- Next: the Orchestrator stages (lock), the owner tests at 17:00; then docs/merge or "Tried and rejected".
- Workarounds to remove if adopted: #17. Docs PR #19 (acpi/*.dsl) waits; no merge on 2026-12-01.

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

## Earlier
- **E-WiFi2 (#12, merged b2b2252, soak waived by the owner):** the candidate is at `temp/ewifi2-candidate/EFI/OC` (recipe beside it). Four files change, the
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
