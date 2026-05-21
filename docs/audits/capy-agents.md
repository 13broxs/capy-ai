# Audit — capy-agents (CAPY)

Lokasi sumber: `apps/capy-agents/`
Audit terbaru: 2026-05-21
Versi runtime: 3.0.0

## Ringkasan

Refactor **v3.0 globalized** mencabut seluruh residu micro.fun
(PvE / PvP / VIT-STR-AGI-INT / zone tables / `discord.gg/microfun` / SSH
hardening / MetaMask-only install) dan menggantinya dengan runtime
**domain-neutral**. Sistem multi-agent sekarang tidak lagi mengasumsikan
satu vertikal: target profile (browser-driven game, points campaign,
governance, DEX volume, NFT marketplace, infra, identity, mobile app, dll.)
dideklarasikan di `target_cfg` dan dipipakan ke 5 agen canonical:

- `WorkerAgent`       — workflow loop (eks-`GrinderAgent`)
- `StrategistAgent`   — high-stakes decision (eks-`FighterAgent`)
- `CuratorAgent`      — task sweep (eks-`QuesterAgent`)
- `CommunicatorAgent` — off-target engagement (eks-`SocializerAgent`)
- `WatcherAgent`      — health & anomaly monitoring

Wallet backend dipluginkan (`metamask | rabby | phantom | custom:*`).
Capability flags canonical (`workflow / decision / tasks / engagement /
health`) menggantikan flag domain-specific lama, dengan alias backward-compat
(`pve / pvp / quests / social`) untuk transisi target profile yang masih
memakai vocabulary lama.

## Dokumen terkait

- @apps/capy-agents/AUDIT.md     — audit lengkap v3.0 (root-cause + diff
  besar + checklist alias)
- @apps/capy-agents/CHANGELOG.md — changelog implementasi v2.x → v3.0
- @apps/capy-agents/README.md    — README pengguna versi globalized
- @apps/capy-agents/knowledge-base/archetypes/index.md — 12 archetype
  methodology yang diranking ResearcherAgent
- @apps/capy-agents/knowledge-base/index.md — index core knowledge-base
- @apps/capy-agents/skills/REGISTRY.md — routing table skill canonical

## Status verifikasi

- `python -m unittest discover tests -v` — 107 tests, semua hijau.
- `python verify_install.py` — banner `=== CAPY v3.0.0 — Ready ===`,
  provider registry + wallet backend registry termuat tanpa error.
- Stale-string sweep menyisakan referensi *yang sengaja dipertahankan*
  (alias legacy, off-limits callouts, brand "Phantom Wallet").
