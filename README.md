> [!IMPORTANT]
> **About this fork (Python 3 / Ren'Py 8.6.2):**
> - This fork was created with the help of AI because the official version (Python 2 / Ren'Py 6) frequently breaks on my CachyOS system. It is **not** intended for mass use or as an official distribution, though anyone is free to use it as a reference or create a more serious fork.
> - **Compatibility warning:** This build **only works on a modified version of DDLC that has also been ported to Python 3 and Ren'Py 8**. Do **not** install it over a standard (Python 2 / Ren'Py 6) copy of DDLC.
> - **No pre-built releases:** There are no release downloads or installers provided in this fork. The only way to use it is to assemble and compile it from source using the Ren'Py 8 SDK.

![Monika After Story](Monika%20After%20Story/game/mod_assets/menu_new.png)

# Monika After Story — Unofficial Python 3 / Ren'Py 8 Fork

Unofficial port of **Monika After Story (`v0.12.20`)** to **Python 3 / Ren'Py 8.6.2**, based on the upstream project [Monika-After-Story/MonikaModDev](https://github.com/Monika-After-Story/MonikaModDev).

## Key Differences from Upstream

- **Python 3 / Ren'Py 8.6.2 compatibility:** Updated `.rpy` scripts, bundled `python-packages`, Ren'Py 8 GL2 shaders (`MASDissolve`), SDL2 key constants, and dynamic sprite registration (`is_r7` check).
- **Isolated save directory:** `renpy.config.save_directory` in `game/0config.rpy` is set to `"Monika After Story-py3"` so it never touches or overwrites your official MAS `persistent` save data.
- **DDLC Py3 save import priority:** `game/import_ddlc.rpy` checks `DDLC-*-py3/persistent` before falling back to vanilla DDLC save paths.
- **Safe in-game updater:** Clicking **Update Version** checks for new official releases and downloads only the release `.zip` into `<game_root>/updates_pendientes/` without extracting, restarting, or overwriting any Python 3 files.

## Prerequisites

1. A copy of **Doki Doki Literature Club! (1.1.1)** already ported to **Python 3 / Ren'Py 8.6.2** (containing the Ren'Py 8 `renpy/` and `lib/` runtime, `DDLC.py`/`DDLC.sh`/`DDLC.exe`, original `audio.rpa`, `images.rpa`, `fonts.rpa`, and **no** Python 2 `.rpyc` files or legacy `scripts.rpa`).
2. **Ren'Py 8.6.2 SDK** (to compile `.rpy` scripts into `.rpyc` and run `lint`).
3. A clone of this repository:
   ```bash
   git clone https://github.com/JefeMaestro6117/MonikaModDev.git
   ```

## Building & Running from Source

### Linux

Assume you have:
- `DDLC-1.1.1-py3/` — your clean Python 3 / Ren'Py 8 DDLC base
- `renpy-8.6.2-sdk/` — the Ren'Py 8.6.2 SDK
- `MonikaModDev/` — this repository

```bash
# 1. Create a separate folder for MAS from your Py3 DDLC base
cp -a DDLC-1.1.1-py3 DDLC-MAS-py3
rm -rf DDLC-MAS-py3/game/*.rpyc DDLC-MAS-py3/game/cache

# 2. Copy MAS game files (excluding the dev/ folder)
for item in "MonikaModDev/Monika After Story/game"/*; do
    [ "$(basename "$item")" = "dev" ] && continue
    cp -a "$item" DDLC-MAS-py3/game/
done

# 3. Ensure executable permissions on Linux launchers & Stockfish
chmod +x DDLC-MAS-py3/DDLC.sh
chmod +x DDLC-MAS-py3/game/mod_assets/games/chess/stockfish_8_linux_x64

# 4. Compile scripts and verify with Ren'Py 8 lint
./renpy-8.6.2-sdk/renpy.sh DDLC-MAS-py3 lint

# 5. Launch the game
cd DDLC-MAS-py3 && ./DDLC.sh
```

### Windows (PowerShell)

Assume you have `DDLC-1.1.1-py3\`, `renpy-8.6.2-sdk\`, and `MonikaModDev\` in the same working directory:

```powershell
# 1. Create a separate folder for MAS from your Py3 DDLC base
Copy-Item -Recurse -Force DDLC-1.1.1-py3 DDLC-MAS-py3
Remove-Item -Force -ErrorAction SilentlyContinue DDLC-MAS-py3\game\*.rpyc
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue DDLC-MAS-py3\game\cache

# 2. Copy MAS game files (excluding the dev\ folder)
Get-ChildItem "MonikaModDev\Monika After Story\game" | Where-Object { $_.Name -ne "dev" } | ForEach-Object {
    Copy-Item -Recurse -Force $_.FullName DDLC-MAS-py3\game\
}

# 3. Compile scripts and verify with Ren'Py 8 lint
.\renpy-8.6.2-sdk\renpy.exe DDLC-MAS-py3 lint

# 4. Launch the game
.\DDLC-MAS-py3\DDLC.exe
```

> [!NOTE]
> The first run (or running `lint`) compiles all `.rpy` scripts into fresh Python 3 `.rpyc` files automatically. If you want to use your own save directory name, edit `renpy.config.save_directory` in `Monika After Story/game/0config.rpy` before launching.

## Credits & License

This is an unofficial fork of [Monika After Story](https://github.com/Monika-After-Story/MonikaModDev), an open-source fan mod for [Doki Doki Literature Club](https://ddlc.moe/) by [Team Salvato](https://teamsalvato.com/). All original characters and DDLC assets belong to Team Salvato, and all original MAS content belongs to the Monika After Story developers and contributors. See [LICENSE.md](LICENSE.md) and [CREDITS.md](CREDITS.md) for details.
