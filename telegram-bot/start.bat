@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
where py >nul 2>nul && (py -3 bot.py & goto end)
where python >nul 2>nul && (python bot.py & goto end)
echo Python не найден. Установите его с https://www.python.org/downloads/
echo При установке поставьте галочку "Add python.exe to PATH".
:end
pause
