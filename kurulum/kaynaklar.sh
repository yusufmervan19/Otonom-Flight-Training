#!/usr/bin/env bash
# ArduPilot, ardupilot_gazebo ve SITL_Models'i test edilen sürümlerle indirir ve derler.
# kurulum/ubuntu.sh ve kurulum/macos.sh bunu en sonda çağırır; tek başına da çalıştırılabilir.
# Tekrar çalıştırmak güvenlidir: indirilmiş olanı atlar, sadece derlemeyi günceller.
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
source "$KOK/ortam.sh"

ARDUPILOT_TAG=Plane-4.7.1
ARDUPILOT_GAZEBO_COMMIT=082a0fe231f6e63bc8d1598f1cba461d9e2ea7f5
SITL_MODELS_COMMIT=25bc38ed8c6c0345840159a8cbc0b02781d52f3c

mkdir -p "$KAYNAK_DIR"; cd "$KAYNAK_DIR"
echo ">> Kaynak klasörü: $KAYNAK_DIR"

if [ "$(uname)" = "Darwin" ]; then
  PATH="$KOK/venv/bin:$PATH"       # waf, venv'deki empy/pexpect'i kullansın
  CEKIRDEK=$(sysctl -n hw.ncpu)
  CMAKE_EK=(-DCMAKE_PREFIX_PATH="$(brew --prefix qt@5)")   # qt@5 keg-only, cmake kendisi bulamıyor
else
  CEKIRDEK=$(nproc)
  CMAKE_EK=()
fi

# 1) ArduPilot (Plane kararlı sürüm) + SITL derlemesi (~3-10 dk)
if [ ! -d ardupilot ]; then
  git clone --branch "$ARDUPILOT_TAG" --recurse-submodules --shallow-submodules --depth 1 \
      https://github.com/ArduPilot/ardupilot.git
  if [ "$(uname)" != "Darwin" ]; then
    # Ubuntu: derleyici, MAVProxy, empy vb. (sudo ister). ~/.profile'a satır ekler.
    ardupilot/Tools/environment_install/install-prereqs-ubuntu.sh -y
    # Bu betik PATH'i ~/.profile'a yazar; bu oturumda da geçerli olsun
    # shellcheck disable=SC1090
    source ~/.profile || true
  fi
fi
( cd ardupilot && ./waf configure --board sitl && ./waf plane )

# 2) ardupilot_gazebo: Gazebo ile SITL'i bağlayan eklenti (ArduPilotPlugin)
if [ ! -d ardupilot_gazebo ]; then
  git clone https://github.com/ArduPilot/ardupilot_gazebo.git
  git -C ardupilot_gazebo checkout -q "$ARDUPILOT_GAZEBO_COMMIT"
fi
mkdir -p ardupilot_gazebo/build
( cd ardupilot_gazebo/build \
  && GZ_VERSION=harmonic cmake .. -DCMAKE_BUILD_TYPE=RelWithDebInfo ${CMAKE_EK[@]+"${CMAKE_EK[@]}"} \
  && make -j"$CEKIRDEK" )

# 3) SITL_Models: Mini Talon V-tail modeli, pist dünyası ve parametre dosyası (yalnız Gazebo klasörü)
if [ ! -d SITL_Models ]; then
  git clone --filter=blob:none --sparse https://github.com/ArduPilot/SITL_Models.git
  git -C SITL_Models sparse-checkout set Gazebo
  git -C SITL_Models checkout -q "$SITL_MODELS_COMMIT"
fi

echo ">> Kaynaklar hazır. Simülasyonu başlat:  ./sim.sh --wipe"
