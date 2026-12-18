"""Where the original game files are: beside this folder (Spellbound/ and sspp/ of this repository), or in extracted/ inside it."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = next((p for p in (os.path.realpath(os.path.join(HERE, *up)) for up in (('..', 'extracted'), ('..', '..'))) if os.path.isdir(os.path.join(p, 'Spellbound'))), None)
if not GAME:
    raise SystemExit('The game files are missing: Spellbound/ and sspp/ have to be beside the revival/ folder.')
