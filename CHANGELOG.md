# Changelog

Generated automatically from the releases of [EchoStretch/kstuff-ng](https://github.com/EchoStretch/kstuff-ng/releases).

## v1.05 — 2026-12-16

**Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @Pharaoh2k, @ArkSama, @AsakuraFuuko, @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif and everyone else who contributed. Your work and support are greatly appreciated!

**Changes since v1.04:**

- Significantly reduced background CPU overhead during normal system use and game launches by pre-filtering ShellCore NPDRM ioctl hooks and caching the active firmware profile per CPU, verified on FW 4.03 and 13.60 (Thanks to @Pharaoh2k).
- Fixed a rare CPU hang that could occur when a thread entered UELF with a pending floating-point exception (Thanks to @Pharaoh2k).
- Improved Rest Mode stability by handling standby resume states cleanly and rolling back suspend hooks if sleep preparation fails (Thanks to @Pharaoh2k).
- Hardened PS5 FPKG patching, plaintext mounting, fake-key handling, and FSELF verification for more reliable game loading (Thanks to @Pharaoh2k).
- Improved ShellUI patching safety and reduced idle background polling when ShellUI is already patched (Thanks to @Pharaoh2k).
- Fixed internal syscall lookup, debug-register cleanup, diagnostic snapshot bounds checks, and incremental build dependencies (Thanks to @Pharaoh2k).

Recommended startup sequence for maximum loading speed: kstuff-ng -> *shadowmountplus -> nanodns -> ftpsrv
*Use shadowmountplus only if needed (unnecessary for FPKGs, for example).

📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.05)

## v1.04 — 2026-12-04

### Kstuff-NG 1.04 Beta
**Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @ArkSama, @AsakuraFuuko,  @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif  and everyone else who contributed. Your work and support are greatly appreciated!

**Changes since v1.03:**

- Faster startup and FPKG patch installation  (Thanks to @Pharaoh2k).
- Fixed a kernel panic that could occur when launching a kstuff (Thanks to @Pharaoh2k). 
- Improved stability during rest mode, game loading, and ShellUI patching.
- Fixed occasional app.db patch failures.
- Hardened SELF, RIF, and legacy EEKPFS handling with additional bounds checks.
- Removed unused debugger code and disabled pre-worker A53 reads; improved build reliability and diagnostics.

Recommended startup sequence for maximum loading speed: kstuff-ng -> shadowmountplus -> nanodns -> ftpsrv

📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.04)

## v1.03 — 2026-12-03

### Kstuff-ng 1.03 Beta
**Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @ArkSama, @AsakuraFuuko,  @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif  and everyone else who contributed. Your work and support are greatly appreciated!

**Changes since v1.02:**
- Improved FPKG installation reliability: retry the bootstrap on the other A53 lane and, when both lanes run the stock handler, retry the full installation cycle.
- Use the GET_BACKTRACE dispatch table for the 11.60+ FPKG bootstrap.
- Fix A53 D-cache invalidation so the worker also reads the final cache line of its request. Thanks to @Pharaoh2k for [PR #24](https://github.com/EchoStretch/kstuff-ng/pull/24).
- Prevent duplicate FPKG scope and plaintext latch slots for the same thread. Thanks to @Pharaoh2k for [PR #26](https://github.com/EchoStretch/kstuff-ng/pull/26).
- Return EFAULT when remote syscall preparation fails after resolution. Thanks to @Pharaoh2k for [PR #25](https://github.com/EchoStretch/kstuff-ng/pull/25).
- Retry ShellUI patches as the process and trophy libraries become ready, and improve the bounded ShellCore patch scan on DevKit and TestKit.
- Remove unused folder and image mounting code.


📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.03)

## v1.02 — 2026-12-02

**Kstuff-ng 1.02 Beta Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @ArkSama, @AsakuraFuuko,  @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif  and everyone else who contributed. Your work and support are greatly appreciated!

🔹 Changelog
- Added Devkit/Testkit support
- Fixed a regression in SELF launching from version 1.01

📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.02)

## v1.01 — 2026-11-30

**Kstuff-ng 1.01 Beta Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @ArkSama, @AsakuraFuuko,  @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif  and everyone else who contributed. Your work and support are greatly appreciated!

🔹 Changelog
- Improved FPKG installation reliability, including MDSR stabilization and GET_BACKTRACE response handling.
- Fixed repeated FPKG installation attempts on 12.xx firmware.
- Optimized PFS AES-XTS reads and HMAC processing.
- Reduced repeated memory mappings during SELF loading and chained crypto requests.
- Added automated release builds, CodeQL checks, and pinned crypto library submodules.



📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.01)

## v1.00 — 2026-11-30

**Kstuff-ng 1.00 Beta Supports Firmware 1.00-13.60**

A huge thanks to @sleirsgoevy for the help and creating this project, and to @drakmor, @ArkSama, @AsakuraFuuko,  @zecoxao, @flatz, @idlesauce, @buzzer-re and @Al-Azif  and everyone else who contributed. Your work and support are greatly appreciated!

🔹 Changelog
New Kstuff-NG design by @EchoStretch
FPKG support method for firmware 12.00–13.60 by @AsakuraFuuko
Integrated FPKG support for firmware 12.00–13.60 by @drakmor
Cleaned up code by @drakmor

📂 Original Source:
[github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb](https://github.com/sleirsgoevy/ps4jb-payloads/tree/bd-jb)

[Release page](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.00)
