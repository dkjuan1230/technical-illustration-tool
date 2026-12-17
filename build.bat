@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt || exit /b 1
python -m PyInstaller --noconfirm --clean --windowed --onefile --name UPModel --distpath . main.py
pause
