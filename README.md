# Clarity

A Decky Loader plugin for Windows that installs [OptiScaler](https://github.com/optiscaler/OptiScaler) into a game,
lets you pick the AMD FSR 4 model (Lite, Standard or Auto) and turn frame generation on or off per game, and removes
it again cleanly. Unofficial. Licensed GPL-3.0-only (see `LICENSE` and `THIRD-PARTY-NOTICES.md`).

## Features

- Game list: installed Steam games (found through Steam's own library files), plus games added by hand (Epic, GOG,
  anything) by picking the folder with the game's .exe.
- Per game: Install / Remove OptiScaler, FSR 4 model (Lite, Standard, Auto), frame generation On / Off, and the game
  folder (found automatically, changeable). Changes apply the next time the game starts.
- The AMD FSR 4 files (`amdxcffx64.dll`, `amdvkffx64.dll`) are taken from the AMD driver (Windows driver store) or
  from a folder you pick; both must pass Windows' signature check. They are never shipped with Clarity.
- Safe install: every game file Clarity would overwrite is backed up first, a receipt lists what was added, and
  Remove puts the folder back exactly as it was. A file a game update changed since is left alone and reported.
- Refuses to touch a game while it is running, or one where OptiScaler was installed by something else.
- Anti-cheat warning: a game that ships Easy Anti-Cheat or BattlEye files shows "Uses anti-cheat" and needs a
  second tap (Install anyway) to install. OptiScaler's own README says not to use it in online games because it may
  trigger anti-cheat and cause bans; anti-cheat built into a game or installed system-wide (e.g. Valve's VAC) leaves
  no files, so the panel also carries a standing "don't use it in online games" note.

The FSR 4 model and frame generation are OptiScaler settings (`OptiScaler.ini`): Lite is `Fsr4Model=3` with
`Fsr4GpuSupport=4`, Standard is `Fsr4Model=1` with `Fsr4GpuSupport=2`, both with `Dx12Upscaler=ffx`; frame generation
On is `[FrameGen] Enabled=true`, `FGInput=upscaler`, `FGOutput=fsrfg`. OptiScaler's in-game menu (Insert) can still
change them while playing.

Current limits: DirectX 12 games only (others show a warning); no Xbox app / Game Pass games (Windows locks their
folders); OptiScaler updates come with new Clarity releases.

## Support

If Clarity is useful to you, you can support its development on Ko-fi: https://ko-fi.com/musika

## Build

```
npm install
npm run typecheck
npm run build
powershell -NoProfile -ExecutionPolicy Bypass -File tools\pack-optiscaler.ps1
```

`npm run build` writes `dist/index.js`; `tools\pack-optiscaler.ps1` unpacks the OptiScaler archive (default
`X:\Programs\Optiscaler\OptiScaler_v10.0.0-pre_20261022.7z`, or `-Archive <path>`) into `bin\optiscaler` (git-ignored).
`tools\release.ps1` makes `clarity-<version>.zip`.

A plugin folder for Decky contains:

```
plugin.json
package.json
main.py
py_modules\
dist\
bin\optiscaler\
LICENSE
THIRD-PARTY-NOTICES.md
```

Download size: about 126 MB (OptiScaler's files are most of it).

## Tests

None of the tests touch real games:

```
python -m venv .venv
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest -q tests
node --test tests/frontend/*.test.mjs
```
