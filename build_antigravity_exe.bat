@echo off
setlocal
echo Building Antigravity.exe (Google Antigravity DeepSeek Edition)...
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python -m jarvis.icon_gen
pyinstaller --clean --noconfirm antigravity.spec
echo.
echo Done! Output: dist\Antigravity.exe
pause
