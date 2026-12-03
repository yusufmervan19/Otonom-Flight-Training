#!/usr/bin/env bash
# Ubuntu 22.04 (x86_64 / ARM64) için tam kurulum: Gazebo Harmonic + ArduPilot SITL + Python ortamı.
# Kullanım:  kurulum/ubuntu.sh        (sudo şifresi sorar; toplam ~20-30 dk)
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KOK"

echo "=== 1/4 Gazebo Harmonic (OSRF apt deposu) ==="
sudo apt-get update
sudo apt-get install -y curl lsb-release gnupg git python3-venv python3-tk   # python3-tk: Ders 8 arayüzü
sudo curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
  --output /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null
sudo apt-get update
sudo apt-get install -y gz-harmonic

echo "=== 2/4 ardupilot_gazebo derleme bağımlılıkları ==="
# rapidjson: SITL <-> Gazebo JSON mesajları, gstreamer: kamera eklentisi
sudo apt-get install -y rapidjson-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev

echo "=== 3/4 Python ortamı (ders kodları için pymavlink) ==="
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt

echo "=== 4/4 ArduPilot, ardupilot_gazebo, SITL_Models ==="
kurulum/kaynaklar.sh

echo
echo "Kurulum bitti. Gazebo: $(gz sim --versions)"
echo "ÖNEMLİ: ArduPilot kurulumu ~/.profile'a satır ekledi. Oturumu kapatıp açın (veya: source ~/.profile)."
echo "Sonra:  ./sim.sh --wipe"
