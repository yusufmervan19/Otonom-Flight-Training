# Otonom Uçuş Eğitimi – ortam değişkenleri
# Kullanım (bash veya zsh):  source ortam.sh
#
# Bu dosya Gazebo'ya eklentilerin/modellerin nerede olduğunu, betiklere de ArduPilot'un
# nerede olduğunu söyler. sim.sh bunu kendisi yükler; elle komut çalıştıracaksan önce source et.

# Bu dosyanın bulunduğu klasör = deponun kökü (bash'te BASH_SOURCE, zsh'te %x)
EGITIM_KOK="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")" && pwd)"
export EGITIM_KOK

# İndirilen/derlenen kaynaklar (ardupilot, ardupilot_gazebo, SITL_Models) burada durur.
# Başka bir yerde zaten kuruluysa çalıştırmadan önce değiştir:  export KAYNAK_DIR=~/savasan_iha
export KAYNAK_DIR="${KAYNAK_DIR:-$EGITIM_KOK/kaynaklar}"

export GZ_VERSION=harmonic
# Gazebo eklentileri (.so / .dylib) – ArduPilotPlugin burada
export GZ_SIM_SYSTEM_PLUGIN_PATH="$KAYNAK_DIR/ardupilot_gazebo/build${GZ_SIM_SYSTEM_PLUGIN_PATH:+:$GZ_SIM_SYSTEM_PLUGIN_PATH}"
# Gazebo'nun model ve dünya (.sdf) arayacağı klasörler
export GZ_SIM_RESOURCE_PATH="$EGITIM_KOK/dersler/01_gazebo_tanisma/uygulama:$KAYNAK_DIR/ardupilot_gazebo/models:$KAYNAK_DIR/ardupilot_gazebo/worlds:$KAYNAK_DIR/SITL_Models/Gazebo/models:$KAYNAK_DIR/SITL_Models/Gazebo/worlds${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"

# ArduPilot'un SITL başlatıcısı
export SIM_VEHICLE="$KAYNAK_DIR/ardupilot/Tools/autotest/sim_vehicle.py"

# Python: ders kodları venv'deki pymavlink'i kullanır
export EGITIM_PY="$EGITIM_KOK/venv/bin/python"
