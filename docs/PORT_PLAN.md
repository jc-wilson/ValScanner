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
- [ ] Single instance: launching again brings the open window forward
- [ ] Loading window while assets download
- [ ] Riot Client restart prompt (with the risk warning) when party detection needs it
- [ ] "Keep disabled" path: app runs with party detection off
- [ ] Update check against ValScanner.com/version.json, update popup
- [ ] Closing while Riot is running keeps the helper in the background until Riot exits
- [ ] Status line ("Waiting for Riot Client...", etc.)
- [ ] Demo mode (`--demo`) and capture mode (`--capture`)

### Live Match
- [ ] Auto-refresh on pregame and in-game events (websocket listener)
- [ ] Manual refresh button
- [ ] Game mode and server
- [ ] Teams split by side; deathmatch splits by index
- [ ] Empty states ("STARTING SIDE: DEFENSE" / "ATTACK")
- [ ] Per player: agent icon, account level, name + tag (hidden names), copy name
- [ ] Name links to tracker.gg; VTL.lol link
- [ ] Party group marker (coloured, with label tooltip)
- [ ] Flag player with a reason; flagged row styling; flag tooltip
- [ ] Remote player icons (from player_icons rules)
- [ ] Co-play count ("Played together N times")
- [ ] Special buddy indicator
- [ ] Skins preview (Vandal/Phantom); click opens full skin view for that player
- [ ] Stats: games, W/L, ACS, KD, HS with colour bands
- [ ] Current rank icon + RR bar, Radiant RR text
- [ ] Peak rank + peak act
- [ ] Recent RR changes (last 3 shown in row)
- [ ] Your own row highlighted
- [ ] Load More Games (5)
- [ ] Dodge Game
- [ ] NEW: player detail panel on click

### Agent Select
- [ ] Agent picker (owned agents, role filters)
- [ ] Random + role tokens; custom random pool
- [ ] Lock Agent button
- [ ] Auto-lock toggle + delay (0-max seconds)
- [ ] Map Specific toggle (only when auto-lock is on)
- [ ] Map-specific agent picker per map (Competitive / Standard sections)

### Loadouts
- [ ] Current loadout grid by weapon
- [ ] Owned skins per weapon, variants (chromas)
- [ ] Presets: create, save, apply, delete, push to game
- [ ] Buddies shown on skins

### Settings / Tools
- [ ] Appear Offline (presence mode) + header indicator
- [ ] Party detection on/off state reflected in tools
- [ ] Queue Snipe: friend picker with search, toggle
- [ ] Theme (dark only for now)
- [ ] Riot Client connection status

### Persistence (app_state)
- [ ] Theme, presence mode, selected agent, custom random pool
- [ ] Auto-lock, delay, map lock, map agent selection
- [ ] Queue snipe friend + enabled
- [ ] Flagged players, co-play history

### Build
- [ ] PyInstaller bundles QML + QtQuick plugins
- [ ] `build_exe.bat` produces a working exe
- [ ] Real-game test by James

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
