#!/usr/bin/env bash
# macOS (Apple Silicon) için tam kurulum, sanal makine YOK: Gazebo Harmonic (Homebrew) +
# ArduPilot SITL + Python ortamı.
# Önce: Xcode Command Line Tools (xcode-select --install) ve Homebrew (https://brew.sh)
# Kullanım:  kurulum/macos.sh        (toplam ~30-60 dk; bir kısmı kaynaktan derleme)
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KOK"
export HOMEBREW_NO_AUTO_UPDATE=1

command -v brew >/dev/null || { echo "HATA: Homebrew yok. https://brew.sh adresinden kur."; exit 1; }

echo "=== 1/4 Gazebo Harmonic (osrf/simulation tap) ==="
brew tap osrf/simulation
# Yeni Homebrew sürümleri üçüncü parti tap'ler için onay istiyor (eski sürümlerde komut yok)
brew trust osrf/simulation 2>/dev/null || true
# openssl@3 ayrı kurulmazsa brew aynı süreçte onu iki kez kilitleyip
# "has already locked .../openssl@3" hatasıyla düşebiliyor
brew install openssl@3
brew install rapidjson gstreamer python@3.13 python-tk@3.13   # python-tk: Ders 8 arayüzü (tkinter)
brew install osrf/simulation/gz-harmonic

echo "=== 2/4 Hazır paket (bottle) uyumsuzluklarını onar ==="
kurulum/macos_gz_onar.sh

echo "=== 3/4 Python ortamı ==="
# macOS'ta sistem Python'u kullanılmaz: MAVProxy ve ArduPilot'un derleme araçları da venv'e girer
"$(brew --prefix python@3.13)/bin/python3.13" -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
venv/bin/pip install MAVProxy pexpect future lxml "empy==3.3.4" setuptools gnureadline

echo "=== 4/4 ArduPilot, ardupilot_gazebo, SITL_Models ==="
kurulum/kaynaklar.sh

echo
echo "Kurulum bitti. Gazebo: $(gz sim --versions)"
echo "Sonra:  ./sim.sh --wipe"
