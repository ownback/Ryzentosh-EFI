# 0007 (DRAFT, not synced to the ESP): give the test container's space back to Omarchy

**Only after** RB-TEST-INSTALL §6.B step 3 (done in macOS while Omarchy was **shut down, not hibernated**) has removed the test container (partition PARTUUID `27E47CA1-2466-416B-A0E8-1995B3510DB9`, start sector 1204224000) from macOS, and the owner has said
"yes" in chat. CHANGES THE DISK: the owner confirms a current backup of the personal files first.

**Partition numbers are not fixed:** the GPT entries were renumbered twice since 2026-12-04. Everything here names
partitions by PARTUUID and start sector; `<L>` is the number of the Linux partition (PARTUUID
`514771D4-4F86-4F28-B87F-89F32C8E1FDD`, start 4196352s) and `<D>` the number of the daily macOS partition (PARTUUID
`C3F0D09D-D020-41B9-9EF4-F8162967C459`, start 1743806464s), both read from `lsblk -o NAME,PARTUUID,START` in Step A.

Goal: grow the Linux partition `<L>` (LUKS2 → btrfs) to the start of the daily macOS partition again (end sector
**1743806463**, as before bridge 0002). The ESP and the daily partition `<D>` are never touched. `/boot`, `limine.conf`, the ESP, UUIDs, `/etc/fstab` and
`/etc/crypttab` stay unchanged: growing doesn't change any UUID.

## Step A: checks (read-only). Write everything to `outbox/0007-grow-linux/check.txt`. Stop at the first mismatch

0. `lsblk -o NAME,PARTUUID,START /dev/nvme0n1`: note `<L>` and `<D>` by the PARTUUIDs above. **Stop** if either
   PARTUUID is missing or its start differs, or if PARTUUID `27E47CA1-…` still exists.
1. `sudo parted -s /dev/nvme0n1 unit s print free`
   - ESP 2048–4196351s, `<L>` 4196352–1204223999s, **free space 1204224000–1743806463s**, `<D>` starts at 1743806464s.
   - **Stop** if anything sits between `<L>` and `<D>` (the APFS container wasn't removed), or if `<D>`'s start differs.
2. `sudo cryptsetup status root`: LUKS2, offset 32768, size 1196425216 sectors.
3. `sudo btrfs filesystem show /` (devid size 569.50GiB), `sudo btrfs device stats /` (**all 0**, else stop),
   `sudo btrfs balance status /` and `sudo btrfs scrub status /` (none running, else stop).
4. `sudo journalctl -k -b | grep -i -E 'i/o error|csum|nvme.*error'`: **empty**, else stop.
5. `sudo nvme smart-log /dev/nvme0n1`: critical_warning 0, media_errors 0, else stop.
6. `lsblk -o NAME,PARTUUID,UUID > before-uuids.txt` (kept in the outbox, masked when summarised).
7. `cat /proc/cmdline` and `sudo btrfs inspect-internal map-swapfile -r /swap/swapfile`: note `resume_offset` (expected
   1866451; growing doesn't move the swapfile).

## Step B: grow (only after the owner's "yes"). Log every command and its output to `outbox/0007-grow-linux/log.txt`

1. `sudo parted /dev/nvme0n1 unit s resizepart <L> 1743806463s` (interactive: parted asks "Partition is being used. Are you
   sure you want to continue?". The person running the task answers **Yes** only after Step A passed; 0002 used
   `---pretend-input-tty` for the same prompt)
   → check: `parted -s /dev/nvme0n1 unit s print` shows `<L>` ending at 1743806463s and `<D>` unchanged at 1743806464s.
   Allowed notices: "partition is in use" and "You may need to update /etc/fstab" (seen in 0002, harmless: no UUID
   changes). Stop on any other warning or error.
   Then `sudo partprobe /dev/nvme0n1` and check `cat /sys/class/block/nvme0n1p<L>/size` = **1739610112**. Stop if not.
2. `sudo cryptsetup resize root` (no `--size`: fills the partition). **It needs the LUKS passphrase** (key location is the
   keyring). In 0002 a run without input exited 0 and did nothing, so always check the size afterwards
   → check: `cryptsetup status root` size = 1743806464 − 4196352 − 32768 = **1739577344** sectors.
3. `sudo btrfs filesystem resize max /`
   → check: `btrfs filesystem show /` devid size ≈ 829.50GiB; `df -h /`.
4. `sudo btrfs scrub start -B /` → no errors. `map-swapfile` still prints the noted `resume_offset`.
5. `lsblk -o NAME,PARTUUID,UUID` and `diff` against `before-uuids.txt`: **no difference**, else report it.
6. The owner reboots Omarchy once: it unlocks, mounts and resumes.

Write `outbox/0007-grow-linux/DONE` with a summary. Don't touch anything else on the ESP.
