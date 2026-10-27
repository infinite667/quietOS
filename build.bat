@echo off
REM Builds dist\quietOS.exe (asks for admin automatically when launched)
py -m pip install --upgrade pyinstaller
py -m PyInstaller --noconfirm --onefile --windowed --uac-admin --name quietOS --add-data "tweaks.json;." app.py
echo.
echo Done. Your exe is in the dist folder.
echo Optional: create dist\nvidia\ and put nvidiaProfileInspector.exe + your .nip inside.
pause
