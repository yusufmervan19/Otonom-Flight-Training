# Otonom Uçuş Eğitimi

Gazebo + ArduPilot simülasyonunda bir İHA'ya (Mini Talon) otonom kalkış ve iniş yaptıran 8 derslik
eğitim. Dersler tarayıcıda açılan sayfalar: kurulumdan sonra **`BASLA.html`** dosyasına çift tıkla.

## Kurulum

Bir kez yapılır: 20-60 dakika, ~15 GB disk. Önce depoyu indir:

```bash
git clone https://github.com/yusufmervan19/Otonom-Flight-Training.git
cd Otonom-Flight-Training
```

### Ubuntu 22.04

```bash
kurulum/ubuntu.sh
```

`sudo` şifresi sorar. Şunları kurar:

1. **Gazebo Harmonic** (OSRF'nin apt deposundan)
2. **ardupilot_gazebo** eklentisinin derleme bağımlılıkları (rapidjson, GStreamer)
3. **Python ortamı**: `venv/` + `pymavlink`, arayüz için `python3-tk`
4. **ArduPilot Plane-4.7.1** (SITL), **ardupilot_gazebo** eklentisi ve **SITL_Models** (Mini Talon modeli).
   Test edilmiş sürümler `kurulum/kaynaklar.sh` içinde sabit.

Bittiğinde **oturumu kapatıp aç** (veya `source ~/.profile`): ArduPilot'un kurulumu PATH'e satır ekliyor.

> Sanal makinede Gazebo penceresi yavaş olabilir. Pencere olmadan çalıştırmak için `./sim.sh headless`.

### macOS (Apple Silicon)

Önce [Homebrew](https://brew.sh) ve Xcode komut satırı araçları (`xcode-select --install`). Sonra:

```bash
kurulum/macos.sh
```

Sanal makine gerekmez. Şunları kurar:

1. **Gazebo Harmonic**: Homebrew'un `osrf/simulation` deposundan, `python@3.13` ve `python-tk@3.13` ile birlikte
2. **Paket onarımı** (`kurulum/macos_gz_onar.sh`): Gazebo'nun hazır Homebrew paketleri bazen eski bir
   protobuf / dartsim sürümüne bağlı geliyor ve `Library not loaded: ...dylib` hatasıyla açılmıyor. Betik
   bozuk paketleri bulup kaynaktan yeniden derler. Sorun yoksa bir şey yapmaz.
3. **Python ortamı**: `venv/` + `pymavlink`. macOS'ta MAVProxy ve ArduPilot'un derleme araçları da venv'e kurulur.
4. **ArduPilot, ardupilot_gazebo, SITL_Models** (Ubuntu ile aynı sürümler)

> `brew upgrade` sonrası Gazebo açılmazsa: `kurulum/macos_gz_onar.sh && kurulum/kaynaklar.sh`

### Kurulumu doğrula

```bash
./sim.sh --wipe      # Gazebo açılır, pistte uçak görünür, terminalde "Hazır" yazar
./sim.sh stop
```

## Kullanım

```bash
./sim.sh              # simülasyonu aç (Gazebo + ArduPilot)
./sim.sh headless     # Gazebo penceresi olmadan
./sim.sh --wipe       # ayarları sıfırla
./sim.sh stop         # kapat
```

Sonra `BASLA.html`'i aç ve Ders 1'den başla. Her dersin kodu kendi `uygulama/` klasöründe.

| Ders | Konu |
|---|---|
| 1 | Gazebo'yu tanıma |
| 2 | ArduPilot ve MAVProxy |
| 3 | pymavlink ile uçağı dinlemek |
| 4 | Uçağa komut vermek |
| 5 | İlk otonom kalkış |
| 6 | Görev yükleme |
| 7 | Otonom kalkış ve iniş |
| 8 | Düğmeyle kalkış ve iniş (arayüz) |
