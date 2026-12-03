<p align="center">
  <img src=".github/assets/banner.png" alt="Clarity: per-game OptiScaler with AMD FSR 4 Lite and frame generation, for Decky Loader on Windows" width="100%">
</p>

<p align="center">
  <a href="https://github.com/musika08/clarity/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/musika08/clarity?style=for-the-badge&label=release&labelColor=0b1324&color=38bdf8"></a>
  <a href="https://github.com/musika08/clarity/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/musika08/clarity/total?style=for-the-badge&label=downloads&labelColor=0b1324&color=6366f1"></a>
  <a href="LICENSE"><img alt="License GPL-3.0" src="https://img.shields.io/badge/license-GPL--3.0-0d1a33?style=for-the-badge&labelColor=0b1324&color=1e3a8a"></a>
  <a href="https://ko-fi.com/musika"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/support-Ko--fi-38bdf8?style=for-the-badge&logo=kofi&logoColor=white&labelColor=0b1324"></a>
</p>

<p align="center">
  <b>Sharper, smoother games on your Windows handheld, one game at a time.</b><br>
  Clarity installs <a href="https://github.com/optiscaler/OptiScaler">OptiScaler</a> into the games you choose, runs AMD FSR 4 Lite and frame generation, and takes it all back out cleanly.
</p>

<p align="center">
  <a href="#install">Install</a> &nbsp;·&nbsp;
  <a href="#use">Use</a> &nbsp;·&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;·&nbsp;
  <a href="#tested">Tested</a> &nbsp;·&nbsp;
  <a href="#faq">FAQ</a> &nbsp;·&nbsp;
  <a href="#support">Support</a>
</p>

<br>

<table>
  <tr>
    <td width="25%" valign="top"><b>FSR 4 Lite</b><br><sub>AMD's lighter FSR 4 model, made for handhelds and APUs. Standard and Auto are one tap away.</sub></td>
    <td width="25%" valign="top"><b>Frame generation</b><br><sub>FSR frame generation per game, even in games without their own. On or off with one switch.</sub></td>
    <td width="25%" valign="top"><b>Clean remove</b><br><sub>Every replaced file is backed up and every added file is recorded. Remove leaves the folder exactly as it was.</sub></td>
    <td width="25%" valign="top"><b>Careful by default</b><br><sub>Won't touch a running game, warns about anti-cheat, and never ships AMD's files: it uses your driver's.</sub></td>
  </tr>
</table>

<p align="center">
  <img src=".github/assets/panels.png" alt="The Clarity panel in Steam's Quick Access menu: the game list, and the anti-cheat flag, online-games note and settings" width="100%">
</p>

> [!CAUTION]
> **Don't use OptiScaler in online games.** Anti-cheat can treat it as a cheat and ban your account. Clarity flags games that ship Easy Anti-Cheat or BattlEye and asks before installing into them, but anti-cheat built into a game or installed for the whole PC leaves nothing to detect.

## Install

1. Install Decky Loader for Windows with the free [Decky Plugin for Windows](https://github.com/musika08/decky-plugin-for-windows) setup app on your handheld or PC.
2. In Decky, open the **Store**, find **Clarity** and install it.
3. Keep your AMD graphics driver up to date: Clarity takes the FSR 4 files from it.

Or install the zip from the [latest release](https://github.com/musika08/clarity/releases/latest) by hand.

On another Decky build, add the store list yourself: Decky settings, Store, **Custom**, then enter `https://musika08.github.io/decky-windows-store/plugins`. That address is for Decky to read; opening it in a browser only shows the raw plugin list.

## Use

1. Open the Quick Access menu, then **Decky**, then **Clarity**.
2. Pick a game. Steam games are listed automatically; use **Add game** for Epic, GOG or anything else.
3. Choose the **FSR 4 model** (Lite is the default) and turn **Frame generation** on or off.
4. Tap **Install OptiScaler**, then start the game.
5. In the game's graphics settings, pick DLSS (or FSR if there's no DLSS). Press **Insert** for OptiScaler's own menu.

Changes apply the next time the game starts. **Remove OptiScaler** puts the game folder back exactly as it was.

## How it works

<p align="center">
  <img src=".github/assets/how-it-works.png" alt="How Clarity works: pick a game, install, play" width="100%">
</p>

<details>
<summary><b>The settings Clarity writes</b></summary>
<br>

Clarity owns a few lines of the game's `OptiScaler.ini` and leaves every other byte alone:

| Choice | OptiScaler settings |
|---|---|
| Lite | `Fsr4Model=3`, `Fsr4GpuSupport=4`, `Dx12Upscaler=ffx` |
| Standard | `Fsr4Model=1`, `Fsr4GpuSupport=2`, `Dx12Upscaler=ffx` |
| Auto | all three `auto` |
| Frame generation on | `[FrameGen] Enabled=true`, `FGInput=upscaler`, `FGOutput=fsrfg` |
| Frame generation off | `Enabled=false`, `FGInput=auto`, `FGOutput=auto` |

The AMD FSR 4 files (`amdxcffx64.dll` for DirectX 12 and `amdvkffx64.dll`, the only one with the Lite model) come from the AMD driver in the Windows driver store, or from a folder you pick. Both must pass Windows' signature check. Some drivers (AMD's 2.4.0.4541 FSR 4 files among them) ship only `amdxcffx64.dll`: Clarity then uses the Standard model and says so in the panel.

</details>

## Tested

| Device | Game | Result |
|---|---|---|
| ROG Xbox Ally X (Radeon 890M, AMD driver FSR 4 files 2.4.0.4370) | Final Fantasy VII Rebirth | FSR 4 **INT8 Lite** active, FSR frame generation 2x at about 116 FPS, clean remove |
| ROG Xbox Ally X (Radeon 890M, AMD driver FSR 4 files 2.4.0.4541, no `amdvkffx64.dll`), Clarity 0.1.3 | Final Fantasy VII Rebirth | Works with FSR 4 **INT8 Standard** and FSR frame generation |
| ROG Xbox Ally X, Clarity 0.1.3 | Warhammer 40,000: Space Marine 2 | **Doesn't start**: Easy Anti-Cheat rejects OptiScaler's `dxgi.dll` as an untrusted system file (error 0xc000007b). Remove OptiScaler and the game starts again |

> [!NOTE]
> Clarity packs a **pre-release OptiScaler build** (v10.0.0-dev, commit [`fa44a4a8`](https://github.com/optiscaler/OptiScaler/tree/fa44a4a8353fa2efc4e22dc5da4260515606d717)), the first with the FSR 4 Lite model. Results vary by game; Clarity currently targets DirectX 12 games.

## FAQ

<details>
<summary><b>Which games work?</b></summary>
<br>
DirectX 12 games that support DLSS, FSR 2+ or XeSS, which OptiScaler can take over. Clarity warns when a game may not be DirectX 12. Xbox app / Game Pass games aren't supported, because Windows locks their folders.
</details>

<details>
<summary><b>Does it change my game permanently?</b></summary>
<br>
No. Before copying anything, Clarity backs up every game file it would replace and records every file it adds. Remove restores the backups and deletes only Clarity's own files. If a game update changed one of them since, that file is left alone and listed. An install cut short (a crash or power loss) can still be removed.
</details>

<details>
<summary><b>Lite, Standard or Auto?</b></summary>
<br>
<b>Lite</b> is AMD's smaller FSR 4 model, built for handhelds and APUs: the best fit for most portable PCs. <b>Standard</b> is the full INT8 model, heavier but slightly sharper. <b>Auto</b> lets OptiScaler pick for your GPU.
</details>

<details>
<summary><b>I don't have an AMD GPU.</b></summary>
<br>
The FSR 4 files come with AMD's driver, so Clarity finds them automatically only on AMD systems. OptiScaler's notes say the Lite model can run on any GPU; without an AMD driver you'd need to supply the two files yourself and pick their folder in Clarity's settings.
</details>

## Support

If Clarity makes your games look and run better, you can support its development:

<p>
  <a href="https://ko-fi.com/musika"><img alt="Support Musika on Ko-fi" src="https://img.shields.io/badge/Support%20Musika%20on%20Ko--fi-38bdf8?style=for-the-badge&logo=kofi&logoColor=white"></a>
</p>

## Credits

- [OptiScaler](https://github.com/optiscaler/OptiScaler) by cdozdil and contributors (GPL-3.0), packed unchanged.
- AMD FidelityFX Super Resolution 4, from your AMD driver.
- [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) by the Steam Deck Homebrew team.

Clarity is unofficial and not affiliated with AMD, Intel, NVIDIA or the OptiScaler project. Licensed GPL-3.0-only; see [`LICENSE`](LICENSE) and [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).

<details>
<summary><b>For developers: build and test</b></summary>
<br>

```
npm install
npm run typecheck
npm run build
powershell -NoProfile -ExecutionPolicy Bypass -File tools\pack-optiscaler.ps1
```

`npm run build` writes `dist/index.js`; `tools\pack-optiscaler.ps1` unpacks the OptiScaler archive (`-Archive <path>`) into `bin\optiscaler` (git-ignored). `tools\release.ps1` makes `clarity-<version>.zip` (about 126 MB, mostly OptiScaler). `tools\render-assets.ps1` re-renders the README images from `.github\assets\src`.

Tests (none touch real games):

```
python -m venv .venv
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest -q tests
node --test tests/frontend/*.test.mjs
```

</details>
