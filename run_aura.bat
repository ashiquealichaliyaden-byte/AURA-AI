@echo off
cd /d %~dp0
call aura_env\Scripts\activate.bat
pythonw gui.py
