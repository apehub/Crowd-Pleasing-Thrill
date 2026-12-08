@echo off
rem Browser preview of what was extracted from the game: models, animations, flipbooks,
rem textures, audio and texts (web\index.html), and the playable boxing scene (web\boxing.html).
rem It only hands out this workspace to this computer (127.0.0.1). Keep this window open
rem while you look; close it (or press Ctrl+C) to stop the server.
cd /d "%~dp0"
python -I tools\serve.py --port 8765 --open
if errorlevel 1 pause
