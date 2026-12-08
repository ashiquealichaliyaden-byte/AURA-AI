@echo off
cd /d %~dp0
if not exist aura_env py -3.12 -m venv aura_env
call aura_env\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
python -c "import openwakeword; openwakeword.utils.download_models(); print('Hey Jarvis wake model downloaded')"
echo.
echo AURA cloud-only update is ready. Your existing .env is preserved.
echo Run run_aura.bat to start AURA.
pause
