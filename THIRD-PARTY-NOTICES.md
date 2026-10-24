# Third-party notices

Clarity is licensed GPL-3.0-only (see `LICENSE`). It is an unofficial plugin and is not affiliated with AMD, Intel,
NVIDIA or the OptiScaler project.

## Bundled in `dist/index.js`

- `@decky/api` (LGPL-2.1): Decky Loader frontend API.
- `react-icons` (MIT): the plugin icon (Font Awesome icons by Fonticons, Inc., CC BY 4.0, via react-icons).
- `src/picker.ts` and the inline picker in `src/index.tsx` come from the Overdrive plugin (same author, GPL-3.0-only).

`react`, `react-dom` and `@decky/ui` are provided by Decky Loader at run time and are not bundled.

## OptiScaler (packed unchanged in `bin/optiscaler/`)

- Project: OptiScaler, https://github.com/optiscaler/OptiScaler
- Authors: cdozdil and the OptiScaler contributors
- License: GPL-3.0
- Build packed: `OptiScaler_v10.0.0-dev1_20261022` (archive `OptiScaler_v10.0.0-pre_20261022.7z`; `bin/optiscaler/BUILD.txt`
  records its sha256). A pre-release build.
- Source: commit fa44a4a8353fa2efc4e22dc5da4260515606d717
  (https://github.com/optiscaler/OptiScaler/tree/fa44a4a8353fa2efc4e22dc5da4260515606d717), named in the DLL's own
  version resource (`ProductVersion: 10.0.0-dev (fa44a4a8) (20261022_022839)`).
- The archive's own licenses for the libraries it carries ship unchanged in `bin/optiscaler/Licenses/`
  (`DirectX_LICENSE.txt`, `FidelityFX_v2_LICENSE.md`, `XeSS_LICENSE.txt`); Clarity also copies that folder into each
  game it installs into. The two setup scripts (`setup_windows.bat`, `setup_linux.sh`) and
  `OptiScaler/Streamlined_fetcher_windows.bat` are left out; nothing else is changed.

## Not bundled

- `amdxcffx64.dll` and `amdvkffx64.dll` (AMD FSR 4, part of the AMD graphics driver) are AMD's and are never shipped
  with Clarity. Clarity copies them into a game from the AMD driver installed on the PC, or from a folder the user
  picks.
