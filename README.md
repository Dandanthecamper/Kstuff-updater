<div align="center">

<img src="assets/icon.svg" width="128" alt="Kstuff-updater icon">

# Kstuff-updater

### A self-updating **PS5 Payload Manager** source for **kstuff-ng**

![auto-update](https://img.shields.io/badge/auto--update-every%206h-brightgreen)
![format](https://img.shields.io/badge/format-Payload%20Manager%20JSON-blue)
![upstream](https://img.shields.io/badge/upstream-EchoStretch%2Fkstuff--ng-purple)

*Add one link. Get every new kstuff-ng release. Nothing else to do.*

</div>

---

## ⚡ Quick start

1. Open **PS5 Payload Manager** → **Settings** → **Manage Sources** → **Add Source**
2. Paste this link and press **Add**:

```
https://raw.githubusercontent.com/Dandanthecamper/Kstuff-updater/main/kstuff-ng.json
```

3. `kstuff-ng` now shows up in your payload list (category **Kernel Exploit**).

> The console needs internet access to reach GitHub. If adding the source fails, first try
> the official test source `https://raw.githubusercontent.com/itsPLK/ps5-payload-manager/main/test_repo.json`
> to check that your PS5 can reach GitHub at all.

## 🆕 Latest version

<!-- LATEST:START -->
**v1.03** · released 2026-12-03 · [Download kstuff.elf](https://github.com/EchoStretch/kstuff-ng/releases/download/v1.03/kstuff.elf) · [Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.03)

- Supports Firmware 1.00-13.60
- Changes since v1.02
- Improved FPKG installation reliability: retry the bootstrap on the other A53 lane and, when both lanes run the stock handler, retry the full installation cycle
- Use the GETBACKTRACE dispatch table for the 11.60+ FPKG bootstrap
- Retry ShellUI patches as the process and trophy libraries become ready, and improve the bounded ShellCore patch scan on DevKit and TestKit
- Remove unused folder and image mounting code

SHA-256: `f14010100ae5eff5c198f28e66cbe93e5f00c6fc3a276036025ea1e414e3c701`

_Updated automatically. Full history in [CHANGELOG.md](CHANGELOG.md)._
<!-- LATEST:END -->

## 🔄 How the auto-update works

```
 EchoStretch/kstuff-ng ──(new release)──▶  GitHub Action (every hour)
                                                   │
                                  reads latest release + computes SHA-256
                                                   │
                                                   ▼
                                           kstuff-ng.json  ──▶  Payload Manager
```

- `scripts/update.py` picks the newest release by publish date and rewrites `kstuff-ng.json`
  (version, download URL, SHA-256 checksum).
- `.github/workflows/update.yml` runs it every hour (best effort), on demand, and on push, and commits only when something changed.
- Want **stable releases only**? Set `INCLUDE_PRERELEASE` to `"false"` in the workflow file.

## 📦 What this repo is (and isn't)

This repository only hosts a small **JSON index**. It contains **no payload binaries**:
the download link points straight to the official release of
[EchoStretch/kstuff-ng](https://github.com/EchoStretch/kstuff-ng/releases).
Use it only on hardware you own, and at your own risk.

---

## 💙 Thank you, scene devs

None of this exists without the people who spend their nights, weekends and patience
reverse-engineering, debugging and sharing their work **for free**.

- **sleirsgoevy**: author of the original **kstuff**, the foundation everything here is built on.
- **EchoStretch**: for carrying it forward with **kstuff-ng** (and kstuff-lite / kstuff-toggle): the new kstuff-ng design, constant fixes and releases.
- **itsPLK**: for **PS5 Payload Manager**, the tool that makes all of this one tap away.
- **John Törnblom and the ps5-payload-dev crew**: the SDK, ELF loader and the many small servers the whole scene relies on.
- **zecoxao, flatz, idlesauce, buzzer-re, Al-Azif, ArkSama, PSBrew**: contributors credited on the kstuff releases (offsets, syscall hooks, trophy support, PFS compression and more).
- **AsakuraFuuko**: the FPKG support method for firmware 12.00–13.60 in **kstuff-ng**.
- **etaHEN team**: **etaHEN**, the all-in-one homebrew enabler most of the scene runs on.
- **drakmor**: integrated FPKG support (12.00–13.60) and the code cleanup in **kstuff-ng**, plus **ShadowMountPlus**, **nanoDNS**, **ftpsrv-drakmor** and the **kstuff-lite-dr** builds.
- **seregonwar**: **zftpd**, a fast FTP server for the console.
- **earthonion**: **garlic-savemgr**, the save manager.
- **OpenSourcereR-dev**: **ps5debug-NG**, debugging tools for developers.
- **BestPig**: **BackPork**.
- **Every researcher, exploit developer, tester, translator and documentation writer** in the PlayStation homebrew community: the ones who publish write-ups, report bugs, test on every firmware and answer the same question for the hundredth time.

You turn a locked box into a playground, and you do it in the open so the rest of us can learn.
**Thank you.** 🙏

> *If your name or project belongs in this list, open an issue or a pull request and it will be added.*

---

## 🔗 Dev links

| Dev | Profile |
|---|---|
| sleirsgoevy (original kstuff) | [github.com/sleirsgoevy](https://github.com/sleirsgoevy) |
| EchoStretch (kstuff-ng) | [github.com/EchoStretch](https://github.com/EchoStretch) |
| drakmor | [github.com/drakmor](https://github.com/drakmor) |
| AsakuraFuuko | [github.com/AsakuraFuuko](https://github.com/AsakuraFuuko) |
| ArkSama | [github.com/ArkSama](https://github.com/ArkSama) |
| zecoxao | [github.com/zecoxao](https://github.com/zecoxao) |
| flatz | [github.com/flatz](https://github.com/flatz) |
| idlesauce | [github.com/idlesauce](https://github.com/idlesauce) |
| buzzer-re | [github.com/buzzer-re](https://github.com/buzzer-re) |
| Al-Azif | [github.com/Al-Azif](https://github.com/Al-Azif) |
| PSBrew | [github.com/PSBrew](https://github.com/PSBrew) |
| itsPLK (Payload Manager) | [github.com/itsPLK](https://github.com/itsPLK) |
| ps5-payload-dev | [github.com/ps5-payload-dev](https://github.com/ps5-payload-dev) |
| seregonwar (zftpd) | [github.com/seregonwar](https://github.com/seregonwar) |
| LightningMods | [github.com/LightningMods](https://github.com/LightningMods) |

**Projects:** [kstuff-ng](https://github.com/EchoStretch/kstuff-ng) · [kstuff-lite](https://github.com/EchoStretch/kstuff-lite) · [original kstuff source](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb) · [PS5 Payload Manager](https://github.com/itsPLK/ps5-payload-manager) · [ShadowMountPlus](https://github.com/drakmor/ShadowMountPlus)

---

<div align="center">

Made with ❤️ for the scene · Not affiliated with Sony Interactive Entertainment

</div>
