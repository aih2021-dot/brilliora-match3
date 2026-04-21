# Brilliora / Бриллиора

Brilliora is a premium, fully offline Match-3 desktop game built for Windows with a multilingual UI, four visual themes, advanced power-ups, local leaderboards, and no ads.

## Product Concept

- Brand name: `Brilliora`
- Russian localization: `Бриллиора`
- Positioning: a polished, collectible Match-3 with premium presentation and zero monetization friction
- Theme fantasy: one elegant "collection of worlds" brand that lets players swap between Fantasy, Candy, Gems, and Modern Abstract skins

## Tech Stack

- Python 3.12
- `pygame-ce` for the game runtime
- `Pillow` for asset utilities and icon generation
- `PyInstaller` for the Windows standalone build

## Project Structure

```text
Build/            Final packaged output
Assets/           Fonts, audio, generated art, icons
Config/           Levels, themes, localization, default settings
Scripts/          Build and asset generation helpers
src/              Game source
tests/            Simulation and smoke tests
```

## Run

```powershell
& C:\Users\AI\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe main.py
```

## Build Windows Executable

```powershell
powershell -ExecutionPolicy Bypass -File .\Scripts\build_windows.ps1
```

## Controls

- Left click: select and swap gems
- Drag: optional directional swap
- `F11`: toggle fullscreen
- `Esc`: pause / back
- `R`: use a reshuffle charge when available

## Notes

- Save data is written to `%APPDATA%\Brilliora\`
- The build ships fully offline with no ads and no online dependencies
