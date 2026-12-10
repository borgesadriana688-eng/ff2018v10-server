#!/data/data/com.termux/files/usr/bin/bash
# FF2018 v10 no Termux. Portas <1024 (53/80/443) exigem root;
# sem root o servidor sobe so com 3000, 10010 e 10100.
pkg install -y python 2>/dev/null
cd "$(dirname "$0")"
echo "subindo FF2018 v10..."
python server.py
