@echo off
rem Local build: produces dist\QuickPaste.exe
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconsole --onefile --name QuickPaste quickpaste.pyw
echo.
echo Done: dist\QuickPaste.exe
pause
