# Revival server

A second local server for the Flash client (build 45008) in Ruffle, kept in a folder of its own. Nothing outside `revival/` is changed.
It needs Python only, no packages, and reads the game files from `Spellbound/` and `sspp/` next to this folder.

## Start

Windows: double-click `start.bat`. Anywhere else:

    python server/server.py 8123

and open http://localhost:8123/. The start page loads Ruffle 0.8.0 from unpkg.com, so it needs the internet.
It listens on 127.0.0.1 only. Villages are kept in `revival/save/`, with 5 backups each.

## Folders

- `server/`: the server, the rules of the game and the in-memory fixes for the client. The files of the game are never written to.
- `data/`: quests, recipes, prices and texts as plain text files. The game is in Turkish and Spanish.
- `tools/`: tests and the scripts that took the tables in `data/` from the client.
- `screenshots/`

## Tests

    python tools/test_game.py      # rules, save files, client fixes
    python tools/play_life.py      # plays a village from its first minute and all its quests
