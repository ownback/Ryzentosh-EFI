# RB-TEST-INSTALL (draft, work in progress): separate macOS 26.7.1 test installation

Status: **draft, plan only. Nothing is installed, created, resized or staged.** Lead: Ryzentosh-EFI (claude-opus-5-5 / high), 2026-12-04.
Request: owner 2026-12-04 "Yes plan the test install" (Ryzentosh-GPU ADR-0001 owner point 2 / Q6). Owner addition: "Shouldn't we do this externally? Like boot into linux to resize?" → Option L.

## Facts collected so far (read-only)

| Fact | Mark | Source |
|---|---|---|
| disk0 1.0 TB GPT: s1 ESP 2.1 GB, s2 Linux 890.7 GB (type GUID 4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709 = "Linux root x86-64" in the Discoverable Partitions Spec), s3 APFS 107.4 GB | V | `diskutil list physical`, `diskutil info disk0s2` |
| s2 ends exactly where s3 starts (offset 892828909568 B); after s3 only ~20 KB (GPT backup) remain | V | `diskutil info` offsets |
| Container disk1: 77.0 GB in use, **30.4 GB not allocated** (was 36.7 GB in the brief; it shrank since) | V | `diskutil apfs list`, 2026-12-04 |
| Volumes: Data 60.0 GB, Preboot 2.8 GB, Recovery 1.5 GB, System 12.6 GB (seal broken), VM 1 MB; FileVault off | V | `diskutil apfs list` |
| s2 = LUKS2 (aes-xts, 16 MiB header) → btrfs, 829.5 GiB, ~228 GiB used, ~598 GiB free, subvolumes for /, /home, /var/log, pacman cache; 46.2 GiB btrfs swapfile with resume_offset on the cmdline; 5 snapper snapshots | V (Linux, 2026-11-27) | bridge 0001/0002 step A outputs in the control plane's logs-local |
| An older bridge draft 0002 (2026-11-27) already planned a ~260 GiB shrink for a "Ryzentosh-Dev" container; never executed | V | control-plane tools/bridge/inbox/0002 |

## Still to write
Options (same-container volume group vs Option L), install method without a picture, OpenCore picker/default, isolation, graphics before our driver, rollback, owner steps with times, bridge task draft.
