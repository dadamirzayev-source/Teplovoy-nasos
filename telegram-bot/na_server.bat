@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Загрузка бота на сервер ===
echo Сначала закройте окно бота на этом компьютере (start.bat), если оно открыто.
echo.
set /p IP=Введите IP-адрес сервера:
echo.
echo Сервер будет спрашивать пароль root (при вводе символы не видны - это нормально).
echo Если спросит "Are you sure you want to continue connecting" - напишите yes
echo.
ssh root@%IP% "mkdir -p /opt/TeploBot"
set FILES=bot.py calc.py install.sh README.md
if exist token.txt set FILES=%FILES% token.txt
if exist data.json set FILES=%FILES% data.json
scp %FILES% root@%IP%:/opt/TeploBot/
ssh -t root@%IP% "sed -i 's/\r$//' /opt/TeploBot/install.sh && bash /opt/TeploBot/install.sh"
echo.
pause
