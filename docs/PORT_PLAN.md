# Qt Quick port plan

Branch: `feature/qt-quick`. `main` stays on the old Widgets UI until the new UI
has everything on the checklist below and has passed a real-game test.

## How the code will be laid out

```
core/          Riot API, party detection, skins, queue snipe... (unchanged)
backend/       NEW. Everything the app *does*, with no screen code:
  controller.py   AppController (QObject): startup, match listener, refresh,
                  lock/dodge, settings, flags. Exposes properties, signals
                  and slots to QML.
  models.py       PlayerListModel etc. (QAbstractListModel) for QML lists.
  images.py       QQuickImageProvider serving agent/rank/skin/map images.
ui/            NEW. QML files: Main.qml, pages/, components/, Theme.qml.
main_quick.py  NEW. Entry point for the new UI (supports --demo / --capture).
frontend/QApplication.py   OLD UI. Left untouched, still runs as before.
```

Logic is *copied* out of `QApplication.py` into `backend/`, not edited in
place, so the old UI keeps working exactly as it does today. Once the new UI
replaces it, `frontend/QApplication.py` is deleted.

## Decisions

- Theme: one dark theme first. Light later. Other themes (Liquid, Forest,
  Citrus...) only if missed.
- Layout: sidebar with Live Match / Loadouts / Agent Select / Settings, per the
  mockups. The player detail panel on Live Match opens only when a player is
  clicked; otherwise the table uses the full width.
- Review: every screen is checked in demo mode via screenshots before moving on.

## Feature checklist

Tick when the new UI does it. Nothing gets dropped silently.

### Startup and shutdown
- [x] Single instance: launching again brings the open window forward
- [x] Loading window while assets download
- [x] Riot Client restart prompt (with the risk warning) when party detection needs it
- [x] "Keep disabled" path: app runs with party detection off
- [x] Update check against ValScanner.com/version.json, update popup
- [x] Closing while Riot is running keeps the helper in the background until Riot exits
- [x] Status line ("Waiting for Riot Client...", etc.)
- [x] Demo mode (`--demo`) and capture mode (`--capture`)

### Live Match
- [x] Auto-refresh on pregame and in-game events (websocket listener)
- [x] Manual refresh button
- [x] Game mode and server
- [x] Teams split by side; deathmatch splits by index
- [x] Empty states ("STARTING SIDE: DEFENSE" / "ATTACK")
- [x] Per player: agent icon, account level, name + tag (hidden names), copy name
- [x] Name links to tracker.gg; VTL.lol link
- [x] Party group marker (coloured, with label tooltip)
- [x] Flag player with a reason; flagged row styling; flag tooltip
- [x] Remote player icons (from player_icons rules)
- [x] Co-play count ("Played together N times")
- [x] Special buddy indicator
- [x] Skins preview (Vandal/Phantom); click opens full skin view for that player
- [x] Stats: games, W/L, ACS, KD, HS with colour bands
- [x] Current rank icon + RR bar, Radiant RR text
- [x] Peak rank + peak act
- [x] Recent RR changes (last 3 shown in row)
- [x] Your own row highlighted
- [x] Load More Games (5)
- [x] Dodge Game
- [x] NEW: player detail panel on click
- [x] NEW: Dodge asks for confirmation first

### Agent Select
- [x] Agent picker (owned agents, role filters)
- [x] Random + role tokens; custom random pool
- [x] Lock Agent button
- [x] Auto-lock toggle + delay (0-max seconds)
- [x] Map Specific toggle (only when auto-lock is on)
- [x] Map-specific agent picker per map (Competitive / Standard sections)

### Loadouts
- [x] Current loadout grid by weapon
- [x] Owned skins per weapon, variants (chromas)
- [x] Presets: create, save, apply, delete, push to game
- [x] Buddies shown on skins

### Settings / Tools
- [x] Appear Offline (presence mode) + header indicator
- [x] Party detection on/off state reflected in tools
- [x] Queue Snipe: friend picker with search, toggle
- [x] Theme (dark only for now)
- [x] Riot Client connection status

### Persistence (app_state)
- [x] Theme, presence mode, selected agent, custom random pool
- [x] Auto-lock, delay, map lock, map agent selection
- [x] Queue snipe friend + enabled
- [x] Flagged players, co-play history

### Build
- [x] PyInstaller bundles QML + QtQuick plugins
- [x] `build_exe.bat` produces a working exe (built and checked in demo mode with `scripts/exe_check.bat`)
- [ ] Real-game test by James

## Day-to-day commands

| What | How |
|---|---|
| New UI with mock data | double-click `scripts/quick_demo.bat` |
| New UI, real game | `python main_quick.py` |
| Tests + screenshots of every page | double-click `scripts/dev_check.bat`, results in `dev/` |
| Old UI with mock data | double-click `scripts/demo.bat` |
| Build the exe (new UI) | double-click `build_exe.bat` |
| Screenshot the built exe in demo mode | double-click `scripts/exe_check.bat`, results in `dev/exe_shots` |

## Steps

1. Feature checklist (this file).
2. `backend/controller.py` + models, lifted from `QApplication.py`. Tests.
3. QML shell: window, sidebar, dark theme, empty pages. `main_quick.py --demo`.
4. Live Match page.
5. Agent Select page.
6. Loadouts page.
7. Settings page.
8. Build/packaging.
9. Real-game test, then make the new UI the default and delete the old one.
