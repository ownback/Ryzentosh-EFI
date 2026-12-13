# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/). Release stages: research → alpha → beta → stable.

## [Unreleased]
- B1 candidate (PR #43, paired with Ryzentosh-CPU#10): `Kernel/Add` entry for the RyzentoshCPUPM PlugIn after RyzentoshCPUMCEBlock, plus the pinned RyzentoshCPU build from Ryzentosh-CPU 9ab1fe6 (`BINARIES.sha256`, `KEXTS.md` row 8a). No idle-power saving on this board; S3 untested (ownback/Ryzentosh#98).
- **Release 0.1.0-alpha RC (#37):** `EFI/OC/config.plist` is the release config (SIP on, Apple Secure Boot Default,
  boot-args `pci=0x8000000`, no file log, ScanPolicy 0); `release/overlay.py` generates the bench overlays (`rc`,
  `reltest`, `postrc`) and checks them. Soak 12 h 27 min on the `rc` tree, all samples clean; the release config booted,
  Recovery under Secure Boot reached. Folds in #30 (release notes, `prepare-config.py`) and #19.
- Docs: the `acpi/*.dsl` reference copy is removed; Ryzentosh-ACPI v0.1.0 is the source (#19, folded into the RC). No boot-relevant file changes.
- Release 0.1 candidates (draft PRs, never merged; each staged on the bench by the Orchestrator): E-1 RyzentoshSSE out (#29, kept); NVMe built-in (#31, kept); hygiene: ResizeAppleGpuBars 0, AMFIPass and its boot-args out, OpenHfsPlus for HfsPlus (#33, kept); RyzentoshCPU v0.1.0-rc1 for SMCProcessorAMD + AppleMCEReporterDisabler (#34); RyzentoshPlatform v0.1.0-rc1 for USBToolBox + UTBMap (#35, kept); RyzentoshCPU (#34, kept); SIP on + SecureBootModel Default (#36, kept); boot-args `pci=0x8000000` only (#32).
- E-WiFi2 (#12): MtkWirelessWifi and MtkWirelessBT 1.1.1 → 1.1.3 (Dino-VN/MtkWireless). Binaries only; `config.plist` is unchanged.
- Docs: end-state layout (owner decision 2026-11-27). KEXTS.md "Replaced by" names the end-state kexts (RyzentoshCPU, RyzentoshPlatform, RyzentoshWireless, RyzentoshGPU; Lilu and VirtualSMC stay; AMFIPass, VermilionTrust and RyzentoshSSE are removed). The SSDTs are sourced from Ryzentosh-ACPI v0.1.0 (byte-identical). No boot-relevant file changes.
- E-WiFi (#9): AirportMtkWlan 2.3.3 (AWDL beta) tried and rejected. It was worse than MtkWirelessWifi 1.1.1 on Universal Clipboard Mac→iPhone, uplink and responsiveness. The live config is unchanged (E1); see KEXTS.md "Tried and rejected".
- E1 (#4): the live EFI/OC imported as dotfiles (identity placeholders, SSDT sources, USB map, `EFI/BINARIES.sha256`, `docs/LLMs/KEXTS.md`).
- E1 (#4): the AMD_Vanilla kernel patches (no upstream license) are pinned in `kernel-patches.json` and injected at staging, not committed.
- E1 (#4): every boot-arg is kept and justified in KEXTS.md. `debug=0x100` stays until panic-log persistence is proven (#6).
- Research: RB-0003a (25G241 board-id/model branching) and RB-0003b (T2 services, three-class table) findings in `docs/LLMs/re/` (#1, #2).
- Repository created from the Ryzentosh skeleton (2026-11-27).
