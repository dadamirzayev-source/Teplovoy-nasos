#!/bin/bash
# Установка Telegram-бота «Тепло-Подбор» на Ubuntu/Debian сервер как службы (работает 24/7).
set -e
DIR=/opt/TeploBot
cd "$DIR"

if ! command -v python3 >/dev/null; then
  apt-get update -y && apt-get install -y python3
fi

if [ ! -s token.txt ]; then
  echo "Вставьте токен бота от @BotFather и нажмите Enter:"
  read -r TOKEN
  printf '%s' "$TOKEN" > token.txt
fi

id teplobot >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin teplobot
chown -R teplobot:teplobot "$DIR"
chmod 600 token.txt

cat > /etc/systemd/system/teplobot.service <<EOF
[Unit]
Description=Teplo-Podbor Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=teplobot
WorkingDirectory=$DIR
Environment=PYTHONIOENCODING=utf-8
ExecStart=/usr/bin/python3 $DIR/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable teplobot >/dev/null 2>&1
systemctl restart teplobot
sleep 4
echo
if systemctl is-active --quiet teplobot; then
  journalctl -u teplobot -n 3 --no-pager
  echo
  echo "ГОТОВО: бот работает круглосуточно и сам запускается после перезагрузки сервера."
else
  echo "Бот не запустился. Последние сообщения:"
  journalctl -u teplobot -n 15 --no-pager
fi
