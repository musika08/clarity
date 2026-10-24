# Clarity (Decky plugin): design

Date: 2026-10-24. Status: approved in conversation (screens and install flow); awaiting owner review of this written
spec. Not committed (no repo yet).

## In short

Clarity is a Decky plugin for Windows that installs OptiScaler into a chosen game, lets you pick the FSR 4 model
(Lite, Standard or Auto) and turn frame generation on or off per game, and removes it again cleanly. OptiScaler ships
inside the plugin; the two AMD FSR 4 files come from the AMD driver or a folder you choose. Example: open Clarity,
tap Cyberpunk 2077, Install, Lite, frame generation on, start the game.

## 1. Purpose and owner decisions (2026-10-24)

- Name: Clarity. Repo: `X:\Projects\Decky Loader\plugins\clarity` (local; publishing needs the owner's OK).
- Option 1 (per-game picker), not a one-button Lite installer: each game gets Install/Remove, FSR 4 model, frame gen.
- Games: installed Steam games, plus games added by hand (Epic, GOG, anything) by picking their folder.
- Frame generation: per-game On/Off switch.
- OptiScaler is packed inside the plugin (no download at install time).
- The AMD files are NOT packed (AMD's property, and the plugin may go public). They are copied from the AMD driver
  folder, or from a folder the owner chooses (default `X:\Programs\Optiscaler`).
- Other users: AMD users get the files from their driver automatically; non-AMD users must supply them and are told
  so plainly.

## 2. Verified facts this design relies on

- OptiScaler build on hand: `X:\Programs\Optiscaler\OptiScaler_v10.0.0-pre_20261022.7z` (inner folder
  `OptiScaler_v10.0.0-dev1_20261022`, 22 entries, about 210 MB unpacked). It is a pre-release; the latest stable is
  v0.9.4 (2026-07-18), which has no Lite model. OptiScaler is GPL-3.0.
- Archive layout: top level `OptiScaler.dll`, `OptiScaler.ini`, `setup_windows.bat`, `setup_linux.sh`, `Licenses\`
  (DirectX, FidelityFX v2, XeSS licenses), and an `OptiScaler\` subfolder with the FFX, XeSS, dlssg-to-fsr3 DLLs and
  `D3D12_OptiScaler\D3D12Core.dll`. The ini's `[Libraries] OptiDllPath` defaults to `.\OptiScaler`, so the helper
  DLLs live in that subfolder, not loose in the game folder.
- `OptiScaler.ini` settings used (quoted from the file):
  - `[FSR] Fsr4Model`: `0 = FP8 | 1 = INT8 | 2 = INT8 RDNA2 | 3 = INT8 Lite`, default auto ("the best one the GPU
    supports"). "INT8 RDNA2 and INT8 Lite are only in the Vulkan driver FSR (amdvkffx64)". "INT8 Lite only uses
    standard shader features so it can run on any GPU".
  - `[FSR] Fsr4GpuSupport`: `0 = No override | 1 = FP8 | 2 = INT8 | 3 = INT8-2 | 4 = INT8 Lite`.
  - `[FrameGen] Enabled` (true/false), `FGInput` (`nofg, dlssg, nvngxfg, fsrfg, upscaler, fsrfg30, xefg`),
    `FGOutput` (`nofg, fsrfg, xefg, dlssg`).
  - `[Upscalers] Dx12Upscaler` (`xess, fsr21, fsr22, ffx, dlss`, `ffx` = FSR 2.3/3.1/4.x).
- OptiScaler wiki (Manual Installation): put files next to the game's main exe (Unreal: `<Project>\Binaries\Win64`
  or `WinGDK`, ignore `Engine`); rename `OptiScaler.dll` to a proxy name: `dxgi.dll` (preferred), `winmm.dll`,
  `d3d12.dll`, `dbghelp.dll`, `version.dll`, `wininet.dll`, `winhttp.dll`. Keep `OptiScaler.ini` named as is.
- OptiScaler wiki (FSR4 Compatibility List): a local `amdxcffx64.dll` in the game folder is used "instead of the
  global driver's FSR4 for that particular game". RDNA3/3.5 mobile iGPUs are not officially supported yet.
- AMD files: `amdxcffx64.dll` (DX12) and `amdvkffx64.dll` (Vulkan), FileVersion 2.4.0.4370, ProductName "AMD Driver
  Based FidelityFX", Authenticode valid (Microsoft Windows Hardware Compatibility Publisher). This machine (AMD Radeon
  890M) has both at 2.4.0.4370 under
  `C:\Windows\System32\DriverStore\FileRepository\u0205321.inf_amd64_*\B026676\`; older copies (2.3.0.3193,
  1.0.0.40394) sit in other `u0*.inf_amd64_*` folders.

## 3. Screens

Main panel, top to bottom:
1. AMD files status: "AMD FSR 4 files: found (driver 2.4.0.4370)" or "not found, pick folder".
2. Game list: Steam games, then hand-added games. Each row: name and status ("Lite, frame gen on", "Not installed").
3. Add game: pick the folder with the game's main exe.
4. Settings: AMD files source (Automatic from driver / a folder, default `X:\Programs\Optiscaler`); packed OptiScaler
   version (read-only); remove a hand-added game from the list.

Game page, top to bottom:
1. OptiScaler: Install / Remove.
2. FSR 4 model: Lite / Standard / Auto.
3. Frame generation: On / Off.
4. Game folder, with Change.
5. Warning line when relevant: "Close the game first", "This game may not be DirectX 12", "AMD files not found".

Changes apply at the next game start. OptiScaler's in-game menu (Insert key) can still change the model during play.

## 4. Architecture

```
Decky panel (src/index.tsx)
   | callable methods (main.py)
Python backend (py_modules/clarity/)
   steam.py      find Steam, libraries, installed games
   games.py      game list (Steam + hand-added), find the exe folder
   amdfiles.py   find the AMD files (driver store or chosen folder), pick the newest valid pair
   installer.py  install / remove with backups and a receipt
   ini.py        read and write the few OptiScaler.ini keys Clarity owns
   settings.py   plugin settings (hand-added games, AMD source, per-game choices)
bin/optiscaler/  the packed OptiScaler files (unchanged from the archive, minus setup scripts)
```

Same layout and conventions as Overdrive (`plugin.json`, `main.py`, `py_modules`, `dist`, rollup build, pytest and
`node --test`). License GPL-3.0-only, because OptiScaler (GPL-3.0) is redistributed; `THIRD-PARTY-NOTICES.md` names
OptiScaler with a link to its source for the packed build, and the archive's `Licenses\` folder ships unchanged.

## 5. How each piece works

**Finding Steam games (steam.py).** Steam folder from `HKCU\Software\Valve\Steam\SteamPath`. Libraries from
`steamapps\libraryfolders.vdf`; installed games from each library's `steamapps\appmanifest_*.acf` (`appid`, `name`,
`installdir`). Tools and redistributables (Proton, Steamworks Common Redistributables, etc.) are hidden by a small
skip list. A small VDF/ACF text parser lives in the plugin (no new dependency).

**Finding the exe folder (games.py).** Within the install folder: an Unreal `*-Win64-Shipping.exe` or
`*-WinGDK-Shipping.exe` (skipping `Engine\`) wins; otherwise the largest `.exe` that is not a known launcher, crash
reporter or redistributable (`UnityCrashHandler64.exe`, `*setup*`, `vcredist*`, `dxsetup*`, etc.). The result is
remembered per game and can be changed on the game page.

**Finding the AMD files (amdfiles.py).** Automatic: scan
`C:\Windows\System32\DriverStore\FileRepository\u0*.inf_amd64_*\` for folders holding both `amdxcffx64.dll` and
`amdvkffx64.dll`, take the pair with the highest FileVersion. Folder mode: the chosen folder must hold both. A pair is
used only if both files have a valid Authenticode signature; otherwise "AMD files not found" with the reason.

**Install (installer.py).**
1. Refuse if a process with an exe inside the game folder is running ("Close the game first").
2. Pick the proxy name: `dxgi.dll` unless the folder already has one that Clarity did not place, then `winmm.dll`,
   then `version.dll`; none free means "This game already uses all of OptiScaler's file names" and nothing changes.
3. Back up every file that would be overwritten to `<exe folder>\.clarity\backup\`.
4. Copy `OptiScaler.dll` as the proxy name, `OptiScaler.ini`, the `OptiScaler\` subfolder, and the two AMD files.
5. Write the receipt `<exe folder>\.clarity\receipt.json`: Clarity version, OptiScaler build, proxy name, every file
   added, every file replaced (with its backup path and sha256 of what Clarity wrote).
6. Apply the game's model and frame-gen choices to `OptiScaler.ini`.
Any failure part-way rolls back using the steps done so far, so a game is never left half-installed.

**Model and frame generation (ini.py).** Clarity edits only the keys it owns, in place, keeping comments:
- Lite: `Fsr4Model=3`, `Fsr4GpuSupport=4`. Standard: `Fsr4Model=1`, `Fsr4GpuSupport=2`. Auto: both `auto`.
- `Dx12Upscaler=ffx` for Lite and Standard (so FSR 4 is used, not the auto pick); `auto` for Auto.
- Frame gen On: `[FrameGen] Enabled=true`, `FGInput=upscaler`, `FGOutput=fsrfg`. Off: `Enabled=false`, `FGInput=auto`, `FGOutput=auto`.
These values follow the ini's own notes; the exact set is confirmed on the Ally in testing (section 7) and adjusted
here if a game shows FSR 3 or no frame gen.

**Remove.** Refuse if the game is running. Delete each added file whose sha256 still matches the receipt; restore
backups; delete `.clarity\`. A file changed since install (e.g. a game update replaced `dxgi.dll`) is left in place and
listed in the message. A game update that wipes the files shows as "Needs reinstall" on the game page.

**Settings (settings.py).** JSON in `decky.DECKY_PLUGIN_SETTINGS_DIR\clarity.json`: AMD source and folder,
hand-added games (name, exe folder), per-game choices (model, frame gen, chosen exe folder).

## 6. Errors and permissions

- Steam's default library is under `C:\Program Files (x86)\Steam`, which needs admin to write. The plan checks whether
  the Windows loader runs plugin backends elevated (Overdrive uses the `root` flag) and uses the same approach; if a
  write is refused, the message says which folder and why.
- Every message is plain: what happened and what to do next. No silent failures.
- Clarity never touches system files, the registry (beyond reading `SteamPath`), Defender or driver settings.

## 7. Testing

Automatic (no real games touched):
- steam.py: parses sample `libraryfolders.vdf` and `appmanifest_*.acf`, skip list.
- games.py: exe-folder choice on fake Unreal, plain and launcher-heavy folders.
- amdfiles.py: newest valid pair chosen; unsigned or half pair rejected (signature check stubbed).
- installer.py: install, remove and rollback on temp folders, including existing `dxgi.dll`, existing
  `libxess.dll`, files changed after install, and a crash mid-install.
- ini.py: each choice writes exactly the listed keys and keeps everything else byte-for-byte.
- Frontend: panel states via `node --test`.

On the Ally (owner's device): one DX12 Steam game with Lite, frame gen off then on; confirm in OptiScaler's in-game
menu that FSR 4 Lite and FSR frame gen are active; Remove and check the folder matches the pre-install listing.

## 7a. Anti-cheat warning (owner decision 2026-10-24)

OptiScaler's README: "Do not use this mod with online games", it "may trigger anti-cheat software and cause bans".
A game whose folder holds Easy Anti-Cheat or BattlEye files (`EasyAntiCheat\`, `BattlEye\`, `start_protected_game.exe`,
`BEService*.exe`, `BEClient*.dll`; Steam: the install folder, 4 levels; hand-added: the exe folder and two above) shows
"Uses anti-cheat" in the list, a red warning on its page, and Install needs a second tap (Install anyway / Cancel).
Anti-cheat with no files in the game folder can't be seen, so the main panel always says not to use OptiScaler in
online games. On the Ally only Space Marine 2 is detected (Darktide and Dota 2 show nothing).

## 8. Not in this version

- FSR 4 for Vulkan or DX11 games is not targeted (DX12 only, per current Lite reports); such games get the warning.
- No automatic OptiScaler updates; a newer build means a new Clarity release.
- No Xbox app / Game Pass games (their folders are locked by Windows).
- No per-game advanced OptiScaler options; the in-game menu covers those.

## 9. Open items (resolved during the plan, before build)

- Source link: resolved. OptiScaler.dll's version resource reads `10.0.0-dev (fa44a4a8) (20261022_022839)`; commit
  fa44a4a8353fa2efc4e22dc5da4260515606d717 is linked in `THIRD-PARTY-NOTICES.md`.
- Where OptiScaler v10 looks for `amdvkffx64.dll`: resolved on the Ally (2026-10-24). With both AMD files in the exe
  folder, FF7 Rebirth ran FSR 4 "INT8 Lite" (OptiScaler menu), frame gen showed "FSR-FG 2x" at ~116 FPS, and Remove
  left only the game's own files. OptiScaler rewrites OptiScaler.ini at run time as `Key = value`; Clarity keeps
  the spacing and tracks the ini by name.
- Plugin download size: resolved, `clarity-0.1.0.zip` is 125.7 MB (above the 60 to 100 MB estimate; OptiScaler's
  DLLs compress poorly).
