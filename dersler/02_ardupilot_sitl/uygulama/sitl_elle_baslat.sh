#!/usr/bin/env bash
# Ders 2 – Uygulama çözümü (1/2): sim.sh'in yaptığını ADIM ADIM, elle yapmak.
# Amaç: sim.sh'i bir kara kutu olarak değil, üç parçanın birleşimi olarak görmek.
#
# Kullanım (depo kökünden):  dersler/02_ardupilot_sitl/uygulama/sitl_elle_baslat.sh
# Bittiğinde MAVProxy komut satırı açılır (STABILIZE> / MANUAL> istemi). Çıkış: Ctrl+C, sonra ./sim.sh stop
set -euo pipefail
KOK="$(cd "$(dirname "$0")/../../.." && pwd)"
source "$KOK/ortam.sh"
[ "$(uname)" = "Darwin" ] && { PATH="$KOK/venv/bin:$PATH"; unset DISPLAY; }

CALISMA="$KOK/sitl/elle"; mkdir -p "$CALISMA"; cd "$CALISMA"

echo "=== ADIM 1: Gazebo sunucusu (fizik + Mini Talon + ArduPilotPlugin) ==="
# -s: sadece sunucu, -r: hemen çalıştır. Uçaktaki ArduPilotPlugin UDP 9002'yi dinlemeye başlar.
gz sim -s -r -v 3 vtail_runway.sdf > gz_server.log 2>&1 &
echo "    Gazebo PID $!  (log: sitl/elle/gz_server.log)"
sleep 8
echo "    İstersen arayüzü ayrı terminalde aç:  source ortam.sh && gz sim -g"

echo "=== ADIM 2+3: ArduPlane SITL + MAVProxy (sim_vehicle.py ikisini birlikte başlatır) ==="
# -v ArduPlane         : hangi araç yazılımı (Copter, Rover...)
# -f plane --model JSON: fizik SITL'in içinde DEĞİL, dışarıda (Gazebo); JSON ile UDP 9002'den konuşulur
# --add-param-file     : uçağa özel ayarlar. Sonra gelen öncekinin üstüne yazar.
# -w                   : eeprom'u sil, parametreleri dosyalardan sıfırdan yükle
# --out                : MAVLink'i ek adreslere de kopyala (QGC 14550, betikler 14551)
# --no-rebuild         : ArduPilot'u yeniden derlemeye çalışma
exec "$SIM_VEHICLE" -v ArduPlane -f plane --model JSON --no-rebuild -w \
  --add-param-file="$KAYNAK_DIR/SITL_Models/Gazebo/config/mini_talon_vtail.param" \
  --add-param-file="$KOK/params/minitalon_egitim.param" \
  --out udp:127.0.0.1:14550 --out udp:127.0.0.1:14551
