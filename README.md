# Otonom Uçuş Eğitimi – Gazebo + ArduPilot ile otonom kalkış ve iniş

Yeni takım arkadaşları için adım adım eğitim: Gazebo'yu hiç bilmeden başlayıp, sonunda kendi yazdığın
Python koduyla **sabit kanatlı bir İHA'ya (Mini Talon V-tail) tam otonom kalkış, tur ve iniş** yaptırırsın.

Simülasyon: **Gazebo Harmonic + ArduPlane SITL (Plane-4.7.1) + pymavlink**. Ubuntu 22.04'te ve
macOS'ta (Apple Silicon, sanal makinesiz) çalışır.

## Nereden okunur?

**`BASLA.html` dosyasına çift tıkla** – tarayıcıda biçimli açılır: üstteki menüden derslere geçersin,
her dersin sonunda çözüm kodu "Çözümü göster" ile açılır. İnternet gerekmez.

(`.md` dosyaları sayfaların kaynağıdır. GitHub'da zaten biçimli görünürler; VS Code'da **Cmd+Shift+V**
/ **Ctrl+Shift+V** ile önizlenir. Düz metin editöründe `#` işaretleriyle görünmeleri normal.)

## Nasıl çalışılır?

Her ders bir klasör. Her klasörde:

```
dersler/0X_konu/
├── ANLATIM.html    tarayıcıda açılan sayfa (ANLATIM.md'den üretilir)
├── ANLATIM.md      1) Anlatım: kavramlar, komutlar, kod parçaları
│                   2) UYGULAMA: sonunda senin yazacağın program / yapacağın iş
│                   3) DENEMELER: parametre değiştir, gözle, "neden?" diye sor
└── uygulama/       4) Uygulamanın çözüm kodu (çalışır, test edildi)
```

**Önerilen yol:** anlatımı oku → uygulamayı **kendin** yaz → çalıştır → takılırsan `uygulama/`'ya bak →
denemeleri yap. Çözümü kopyalamak yerine kendin yazmak, Ders 7'yi anlamanın tek yolu.

## Dersler

| # | Ders | Uygulama | Süre |
|---|---|---|---|
| 1 | [Gazebo'yu tanıma](dersler/01_gazebo_tanisma/ANLATIM.md) | Kendi dünyanı (SDF) yaz: pist, düşen küre | ~1 sa |
| 2 | [ArduPilot SITL ve MAVProxy](dersler/02_ardupilot_sitl/ANLATIM.md) | Simülasyonu elle başlat, MAVProxy komutlarıyla uçağı kaldır | ~1 sa |
| 3 | [pymavlink ile telemetri](dersler/03_pymavlink_telemetri/ANLATIM.md) | Araca bağlanıp mod, açı, konum, hız okuyan program | ~1-1.5 sa |
| 4 | [Hazırlık, parametre, mod, arm](dersler/04_arm_mod_parametre/ANLATIM.md) | Hazır olmayı bekle, parametre yaz, mod değiştir, arm/disarm — hepsini doğrulayarak | ~1 sa |
| 5 | [İlk otonom kalkış](dersler/05_ilk_kalkis/ANLATIM.md) | TAKEOFF moduyla kalkış ve kalkışı ölçen rapor | ~1-1.5 sa |
| 6 | [Görev (waypoint) yükleme](dersler/06_gorev_yukleme/ANLATIM.md) | Pist etrafında patern görevi oluştur, yükle, geri oku, doğrula | ~1.5 sa |
| 7 | [**Otonom kalkış ve iniş**](dersler/07_otonom_kalkis_inis/ANLATIM.md) | Kalkış → tur → iniş, uçuş raporu ve iniş değerlendirmesi | ~2 sa |

## Klasör yapısı

| Yol | İçerik |
|---|---|
| `BASLA.html` | Başlangıç sayfası: tarayıcıda aç |
| `dersler/` | 7 ders: anlatım (`.html` + `.md`) + uygulama kodu |
| `araclar/html_uret.py` | `.md` anlatımlardan `.html` sayfaları üretir (bir `.md`'yi değiştirdiysen çalıştır) |
| `sim.sh` | Simülasyonu başlatır / durdurur (Gazebo + Mini Talon + SITL) |
| `ortam.sh` | Ortam değişkenleri (Gazebo arama yolları, ArduPilot yolu). `sim.sh` kendisi yükler |
| `params/minitalon_egitim.param` | Mini Talon için ayarlanmış kalkış/iniş parametreleri (açıklamalı) |
| `kurulum/` | Ubuntu ve macOS kurulum betikleri |
| `kaynaklar/` | *(kurulumda oluşur)* ArduPilot, ardupilot_gazebo, SITL_Models |
| `venv/` | *(kurulumda oluşur)* Python sanal ortamı |
| `sitl/`, `loglar/` | *(çalışınca oluşur)* SITL çalışma klasörü, uçuş telemetrisi CSV'leri |

---

## Kurulum

Önce depoyu klonla (klasör adı ve yeri serbest):

```bash
git clone https://github.com/yusufmervan19/Otonom-Flight-Training.git
cd Otonom-Flight-Training
```

Kurulum ~10-15 GB disk ve 20-60 dakika sürer (ArduPilot ve bazı paketler derleniyor). Tek betik:

### Ubuntu 22.04 (x86_64 veya ARM64)

```bash
kurulum/ubuntu.sh
```

Ne yapar:

1. **Gazebo Harmonic**: OSRF'nin apt deposunu ekler, `gz-harmonic` paketini kurar
2. **ardupilot_gazebo bağımlılıkları**: `rapidjson-dev`, GStreamer geliştirme paketleri
3. **Python ortamı**: `venv/` + `pymavlink`
4. **Kaynaklar** (`kurulum/kaynaklar.sh`): ArduPilot Plane-4.7.1'i indirir, ArduPilot'un
   `install-prereqs-ubuntu.sh` betiğiyle derleyici, MAVProxy vb. kurar, SITL'i derler;
   `ardupilot_gazebo` eklentisini ve `SITL_Models`'i (Mini Talon modeli) test edilen sürümleriyle indirip derler

`sudo` şifresi sorar. Bittiğinde **oturumu kapatıp aç** (veya `source ~/.profile`): ArduPilot'un kurulumu
PATH'e satır ekliyor.

> Sanal makinede (UTM, VirtualBox) Gazebo arayüzü yazılımla çizildiği için yavaştır. Arayüzsüz
> `./sim.sh headless` çalıştırıp uçağı QGroundControl'den izlemek daha akıcı olur.

### macOS (Apple Silicon, sanal makinesiz)

Önce [Homebrew](https://brew.sh) ve Xcode komut satırı araçları (`xcode-select --install`). Sonra:

```bash
kurulum/macos.sh
```

Ne yapar:

1. **Gazebo Harmonic**: `osrf/simulation` Homebrew tap'ini ekler ve güvenilir işaretler (`brew trust`),
   `openssl@3`, `rapidjson`, `gstreamer`, `python@3.13` ve `gz-harmonic`'i kurar
2. **Paket onarımı** (`kurulum/macos_gz_onar.sh`): `osrf/simulation`'ın hazır paketleri bazen
   Homebrew'daki protobuf / dartsim'in **eski** sürümüne bağlı derlenmiş oluyor; Gazebo
   `Library not loaded: .../libprotobuf.36.0.0.dylib` hatasıyla açılmaz. Betik tüm Gazebo
   kütüphanelerini tarar ve bozuk olanları kaynaktan yeniden derler. Sorun yoksa bir şey yapmaz
3. **Python ortamı**: `venv/` (Homebrew Python 3.13) + `pymavlink`. macOS'ta sistem Python'u
   kullanılmadığı için **MAVProxy ve ArduPilot'un derleme araçları da venv'e** kurulur
4. **Kaynaklar** (`kurulum/kaynaklar.sh`): Ubuntu'dakiyle aynı sürümler; ArduPilot SITL macOS'ta
   doğrudan derlenir, `ardupilot_gazebo` Qt5 yolu verilerek derlenir

macOS'a özel farklar (hepsini `sim.sh` kendisi halleder, bir şey yapman gerekmez):

- Gazebo sunucusu ve arayüzü **ayrı süreçler** olarak açılır (`gz sim -s` + `gz sim -g`); macOS'ta
  tek komutla (`gz sim dunya.sdf`) arayüz açılmaz
- Port kontrolü `ss` yerine `lsof` ile
- `arduplane` ayrı bir Terminal penceresi açmadan arka planda çalışır (çıktısı `/tmp/ArduPlane.log`)

> **`brew upgrade` sonrası Gazebo açılmazsa:** `kurulum/macos_gz_onar.sh && kurulum/kaynaklar.sh`

### Kurulumu doğrula

```bash
gz sim --versions                       # 8.x
./sim.sh --wipe                         # ilk açılış: Gazebo arayüzü + pistte Mini Talon
venv/bin/python dersler/03_pymavlink_telemetri/uygulama/telemetri_oku.py --sure 10
./sim.sh stop
```

Son komuttan önce `MANUAL  DIS ... GPS fix=6 uydu=10` gibi satırlar görmelisin.

### ArduPilot başka bir yerde zaten kuruluysa

`ortam.sh`, kaynakları varsayılan olarak `kaynaklar/` altında arar. Başka yerdeyse (ör. Golden-Hawks-UAV
kurulumu) tekrar indirmek yerine:

```bash
export KAYNAK_DIR=~/savasan_iha        # ardupilot/, ardupilot_gazebo/, SITL_Models/ burada
```

---

## Simülasyonu çalıştırma

```bash
./sim.sh              # Gazebo sunucu + arayüz + SITL (MAVProxy arka planda)
./sim.sh headless     # arayüz yok, daha az işlemci
./sim.sh nogz         # Gazebo yok, ArduPilot'un kendi basit uçak modeli
./sim.sh --konsol     # MAVProxy komut satırı bu terminalde (Ders 2)
./sim.sh --wipe       # parametreleri sıfırla (ilk açılışta ve "bir şeyler bozuldu"da)
./sim.sh stop         # hepsini kapat
```

`./sim.sh` "Hazır" yazdığında betikler bağlanabilir. Her uçuştan önce simülasyonu **yeniden başlat**;
yoksa uçak önceki uçuşun bittiği yerden (havada ya da pist ucunda) başlar.

| MAVLink portu | Kim kullanır |
|---|---|
| `udp:127.0.0.1:14550` | QGroundControl (açınca kendiliğinden bağlanır) |
| `udp:127.0.0.1:14551` | Ders betikleri (`--baglanti` varsayılanı) |

[QGroundControl](https://docs.qgroundcontrol.com/master/en/qgc-user-guide/getting_started/download_and_install.html)
kurmak isteğe bağlı ama haritada uçağı ve görevi görmek için çok yararlı.

## Sık karşılaşılan sorunlar

| Belirti | Çözüm |
|---|---|
| `HATA: Gazebo eklentisi 9002'de açılmadı` | `sitl/minitalon/gz_server.log`'a bak. Çoğunlukla `kaynaklar/ardupilot_gazebo/build` derlenmemiş: `kurulum/kaynaklar.sh` |
| `HEARTBEAT gelmedi` | Simülasyon açık mı? `./sim.sh` "Hazır" yazdı mı? `sitl/minitalon/sitl.log`'a bak |
| `No module named 'pexpect'` (Ubuntu) | venv etkin bir kabukta `sim_vehicle.py`'yi elle çalıştırma; `sim.sh` bunu kendisi halleder |
| PreArm geçmiyor, araç hazır olmuyor | SITL açılışında 20-40 s normal. Daha uzunsa `./sim.sh --wipe` |
| Uçak kalkmıyor / garip davranıyor | Önceki denemelerde değiştirdiğin parametreler eeprom'da kalır: `./sim.sh --wipe` |
| macOS: `Library not loaded: ...dylib` | `kurulum/macos_gz_onar.sh && kurulum/kaynaklar.sh` |
| Gazebo çok yavaş (RTF düşük) | `./sim.sh headless` + QGroundControl. Uçuş bozulmaz, sadece yavaşlar |

## Anlatımları düzenlemek

Kaynak `.md` dosyalarıdır; `.html`'leri elle düzenleme. Bir `ANLATIM.md`'yi veya bu README'yi
değiştirdikten sonra sayfaları yeniden üret:

```bash
venv/bin/pip install markdown pygments      # bir kez
venv/bin/python araclar/html_uret.py
```

## Kaynaklar

- ArduPlane belgeleri: https://ardupilot.org/plane/ (parametre listesi: *Full Parameter List*)
- MAVLink mesajları: https://mavlink.io/en/messages/common.html
- pymavlink: https://mavlink.io/en/mavgen_python/
- Gazebo Harmonic: https://gazebosim.org/docs/harmonic/
- ardupilot_gazebo: https://github.com/ArduPilot/ardupilot_gazebo
