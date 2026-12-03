#!/usr/bin/env bash
# Simülasyonu başlatır / durdurur: Gazebo + Mini Talon V-tail + ArduPlane SITL
#
# Kullanım:
#   ./sim.sh              Gazebo sunucu + GUI + SITL   (en çok kullanacağın)
#   ./sim.sh headless     GUI yok (daha az işlemci), uçuş yine Gazebo fiziğiyle
#   ./sim.sh nogz         Gazebo yok, ArduPilot'un kendi basit uçak modeli
#   ./sim.sh stop         Hepsini kapat
#
# Ek bayraklar:
#   --wipe     SITL parametrelerini sıfırla (ilk açılışta ve "bir şeyler bozuldu" durumunda)
#   --konsol   MAVProxy komut satırı bu terminalde açılsın (mode, arm throttle, param set ...)
#              Yoksa MAVProxy arka planda çalışır, terminal serbest kalır.
#
# MAVLink çıkışları:
#   udp:127.0.0.1:14550  -> QGroundControl (kendiliğinden bağlanır)
#   udp:127.0.0.1:14551  -> ders betikleri (pymavlink, --baglanti varsayılanı)
set -euo pipefail

KOK="$(cd "$(dirname "$0")" && pwd)"
source "$KOK/ortam.sh"

if [ "$(uname)" = "Darwin" ]; then
  # macOS: MAVProxy ve ArduPilot'un Python araçları venv'de kurulu
  PATH="$KOK/venv/bin:$PATH"
  # DISPLAY varsa sim_vehicle arduplane'i ayrı bir Terminal penceresinde açmaya çalışıyor;
  # kaldırınca arka planda çalışır ve çıktısı /tmp/ArduPlane.log'a gider.
  unset DISPLAY
else
  # Ubuntu: MAVProxy sistem Python'unda kurulu (install-prereqs-ubuntu.sh). venv etkinse
  # "No module named 'pexpect'" hatası çıkıyor -> venv'i PATH'ten çıkar.
  PATH=$(echo "$PATH" | tr ':' '\n' | grep -v "^$KOK/venv/" | paste -sd:); unset VIRTUAL_ENV
fi

MOD="gazebo"; KONSOL=0; WIPE=""
for a in "$@"; do
  case "$a" in
    gazebo|headless|nogz|stop) MOD="$a" ;;
    --konsol) KONSOL=1 ;;
    --wipe)   WIPE="-w" ;;
    *) echo "Bilinmeyen argüman: $a"; sed -n 2,17p "$0"; exit 1 ;;
  esac
done

# UDP portu dinleniyor mu? (Linux: ss, macOS: lsof)
udp_dinleniyor() {
  if command -v ss >/dev/null 2>&1; then ss -uln | grep -q ":$1 "
  else lsof -nP -iUDP:"$1" >/dev/null 2>&1; fi
}

hepsini_durdur() {
  local pids
  # [x]yz hilesi: desen pgrep'in kendi komut satırıyla eşleşmesin
  pids=$( { pgrep -f "[s]im_vehicle.py" || true; pgrep -f "[m]avproxy.py" || true
            pgrep -x arduplane || true; pgrep -f "[g]z sim" || true; } | sort -u | tr '\n' ' ')
  if [ -n "${pids// }" ]; then
    kill $pids 2>/dev/null || true; sleep 2; kill -9 $pids 2>/dev/null || true
    echo "Durduruldu."
  else
    echo "Çalışan simülasyon yok."
  fi
}

if [ "$MOD" = "stop" ]; then hepsini_durdur; exit 0; fi
hepsini_durdur   # önceki oturumdan kalanlar portları tutmasın

[ -x "$SIM_VEHICLE" ] || { echo "HATA: $SIM_VEHICLE yok. Önce kurulumu yap (BASLA.html > Kurulum)."; exit 1; }

COMMON=(-v ArduPlane --no-rebuild $WIPE --out udp:127.0.0.1:14550 --out udp:127.0.0.1:14551)

if [ "$MOD" = "nogz" ]; then
  CALISMA="$KOK/sitl/nogz"; mkdir -p "$CALISMA"; cd "$CALISMA"
  echo ">> Gazebo'suz SITL (ArduPilot'un dahili uçak modeli)"
  CMD=("$SIM_VEHICLE" "${COMMON[@]}" -f plane)
else
  CALISMA="$KOK/sitl/minitalon"; mkdir -p "$CALISMA"; cd "$CALISMA"
  echo ">> Gazebo sunucusu açılıyor: vtail_runway.sdf (log: sitl/minitalon/gz_server.log)"
  nohup gz sim -s -r -v 3 vtail_runway.sdf > gz_server.log 2>&1 &
  # Uçaktaki ArduPilotPlugin, SITL'i UDP 9002'de bekler. Açılana kadar bekle.
  for _ in $(seq 30); do udp_dinleniyor 9002 && break; sleep 1; done
  udp_dinleniyor 9002 || { echo "HATA: Gazebo eklentisi 9002'de açılmadı. sitl/minitalon/gz_server.log'a bak."; exit 1; }
  if [ "$MOD" = "gazebo" ]; then
    echo ">> Gazebo arayüzü açılıyor"
    LP_NUM_THREADS=2 nohup gz sim -g -v 2 > gz_gui.log 2>&1 &
  fi
  # --model JSON: uçağın fiziği SITL'in içinde değil, Gazebo'da hesaplanır
  CMD=("$SIM_VEHICLE" "${COMMON[@]}" -f plane --model JSON
       "--add-param-file=$KAYNAK_DIR/SITL_Models/Gazebo/config/mini_talon_vtail.param"
       "--add-param-file=$KOK/params/minitalon_egitim.param")   # sonra gelen öncelikli
fi

if [ "$KONSOL" = 1 ]; then
  echo ">> SITL + MAVProxy (komut satırı bu terminalde; çıkmak için Ctrl+C, sonra ./sim.sh stop)"
  exec "${CMD[@]}"
else
  CMD+=(--mavproxy-args=--daemon)
  nohup "${CMD[@]}" > sitl.log 2>&1 &
  echo ">> SITL arka planda başlıyor (log: ${CALISMA#$KOK/}/sitl.log)"
  # "ArduPilot Ready" gelene kadar bekle ki betikler hemen bağlanabilsin
  for _ in $(seq 90); do grep -q "ArduPilot Ready" sitl.log 2>/dev/null && break; sleep 1; done
  if grep -q "ArduPilot Ready" sitl.log; then
    echo ">> Hazır. Betikler: udp:127.0.0.1:14551  QGroundControl: 14550  Kapatmak için: ./sim.sh stop"
  else
    echo "UYARI: 90 s içinde 'ArduPilot Ready' gelmedi. ${CALISMA#$KOK/}/sitl.log'a bak."
  fi
fi
