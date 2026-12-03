# Ders 2 – ArduPilot SITL ve MAVProxy

**Hedef:** Otopilotun (ArduPilot) bilgisayarda nasıl çalıştığını, Gazebo'ya nasıl bağlandığını ve
araca MAVProxy komut satırından nasıl komut verildiğini öğrenmek. Dersin sonunda uçağı **tek satır
kod yazmadan**, MAVProxy komutlarıyla kaldıracaksın.

**Süre:** ~1 saat  **Ön koşul:** Ders 1

---

## 1. ArduPilot ve SITL

**ArduPilot** gerçek uçaklarda uçuş kontrol kartında (Pixhawk vb.) çalışan açık kaynak otopilot
yazılımı. Sabit kanat sürümünün adı **ArduPlane**. Sensörleri (IMU, GPS, barometre) okur, durumu
kestirir (EKF), ve kumanda yüzeylerine/motora komut verir.

**SITL** (Software In The Loop): aynı ArduPilot kodunun **bilgisayarda** derlenmiş hali.
Kart yok, sensör yok; sensör verisini bir simülatör sağlar. Bu yüzden simülasyonda yazdığın kod,
parametreler ve görevler gerçek uçakta da aynı şekilde çalışır. Biz Plane-4.7.1 sürümünü kullanıyoruz
(`kaynaklar/ardupilot/build/sitl/bin/arduplane`).

## 2. Üç parça nasıl bağlanıyor?

```
┌──────────────┐  servo PWM (JSON/UDP 9002)  ┌──────────────────────┐
│  arduplane   │ ──────────────────────────> │ Gazebo               │
│  (SITL)      │ <────────────────────────── │  Mini Talon +        │
│              │  IMU, konum, hız (JSON)     │  ArduPilotPlugin     │
└──────┬───────┘                             └──────────────────────┘
       │ MAVLink (TCP 5760)
┌──────┴───────┐  MAVLink (UDP)  ┌─────────────────────────────┐
│  MAVProxy    │ ──────────────> │ 14550: QGroundControl       │
│ (yer istas.) │ ──────────────> │ 14551: bizim Python betikleri│
└──────────────┘                 └─────────────────────────────┘
```

- **Gazebo ↔ SITL:** Uçak modelindeki `ArduPilotPlugin` UDP **9002**'yi dinler. SITL her adımda
  servo çıkışlarını yollar; Gazebo fiziği bir adım ilerletir ve sensör değerlerini geri yollar.
  Buna **lockstep** denir: biri beklerse diğeri de bekler, bu yüzden bilgisayar yavaş da olsa uçuş bozulmaz.
- **Servo kanalları:** `kaynaklar/SITL_Models/Gazebo/models/mini_talon_vtail/model.sdf` içinde
  `<control channel="...">` blokları. Kanal 0 = kanatçıklar (aileron), 1 ve 3 = V-kuyruk
  (ruddervator), 2 = motor. (ArduPilot'ta SERVO1..SERVO4)
- **MAVLink:** Dronların ortak haberleşme dili. Mesajlar: `HEARTBEAT` (ben buradayım + mod),
  `GLOBAL_POSITION_INT` (konum), `COMMAND_LONG` (komut) ... Ders 3'te Python'dan okuyacağız.
- **MAVProxy:** Komut satırı yer istasyonu. SITL'e TCP 5760'tan bağlanır ve MAVLink'i başka
  programlara (QGC, betikler) dağıtır.

`sim_vehicle.py`, ArduPilot'un SITL başlatıcısıdır: arduplane'i ve MAVProxy'yi doğru ayarlarla açar.
`./sim.sh` ise Gazebo'yu + `sim_vehicle.py`'yi bizim ayarlarımızla açan kısayol.
`sim.sh`'i aç ve oku; bu dersin uygulamasında aynısını elle yapacaksın.

## 3. Parametreler

ArduPilot'un davranışı ~1400 **parametre** ile ayarlanır (PID kazançları, kalkış irtifası, limitler...).
Bizim için önemli olanlar `params/minitalon_egitim.param` dosyasında, açıklamalarıyla. Yükleme sırası:

1. ArduPilot varsayılanları
2. `mini_talon_vtail.param` (uçağın modeli için: servo yönleri, PID'ler)
3. `minitalon_egitim.param` (bizim kalkış/iniş ayarlarımız) – sonra geldiği için bunlar geçerli

`--wipe` (`-w`) eeprom'u siler ve bu sırayla sıfırdan yükler. Parametreyi uçuş sırasında
`param set` ile değiştirirsen eeprom'a yazılır ve bir sonraki açılışta da geçerli olur
(ta ki `--wipe` yapana kadar).

## 4. Uçuş modları (ArduPlane)

| Mod | Ne yapar |
|---|---|
| `MANUAL` | Kumanda doğrudan yüzeylere gider, otopilot karışmaz |
| `FBWA` | Kumanda açı ister, otopilot dengeler (yeni pilot modu) |
| `TAKEOFF` | Otomatik kalkış: `TKOFF_ALT`'a tırman, sonra tur at |
| `AUTO` | Yüklenen görevi (waypoint listesi) uygula |
| `LOITER` | Bulunduğu yerde daire çiz |
| `RTL` | Eve (home) dön, üstünde tur at (veya `RTL_AUTOLAND` ile in) |

**Arm:** motorun çalışmasına izin vermek. Arm edilmemiş uçakta motor dönmez. Arm etmeden önce
ArduPilot **PreArm** kontrolleri yapar (GPS kilidi var mı, sensörler sağlıklı mı...). Geçmezse
`PreArm: ...` mesajıyla nedenini söyler.

## 5. MAVProxy temel komutları

```
mode                    # modları listele        mode TAKEOFF   # moda geç
arm throttle            # arm et                 disarm         # disarm et
param show TKOFF_*      # parametre oku          param set TKOFF_ALT 40
status                  # son mesajlar           wp list        # yüklü görev
arm prearms              # PreArm kontrolü        help           # tüm komutlar
```

---

## UYGULAMA – Elle başlat ve MAVProxy ile kaldır

**Bölüm A – sim.sh'i elle yap.** `sim.sh`'e bakmadan (ya da bakıp anlayarak), şu üç adımı yapan bir
betik yaz:

1. Gazebo sunucusunu `vtail_runway.sdf` ile arka planda başlat
2. `sim_vehicle.py`'yi ArduPlane, JSON modeli, iki param dosyası ve `--out udp:127.0.0.1:14550`,
   `--out udp:127.0.0.1:14551` ile çalıştır
3. Ayrı bir terminalde `gz sim -g` ile arayüzü aç

MAVProxy istemi (`MANUAL>`) gelmeli ve birkaç saniye içinde `AP: ArduPilot Ready` görmelisin.

**Bölüm B – MAVProxy ile kalkış.** MAVProxy istemine komut yazarak:

1. `TKOFF_ALT`'ı oku, 40 yap
2. Aracın hazır olduğunu doğrula (PreArm hatası yok)
3. `TAKEOFF` moduna geç, arm et
4. Gazebo'da kalkışı izle; "Takeoff complete" mesajını gör
5. `RTL` ver, uçağın home üzerine dönüp tur attığını izle
6. Kapat: `Ctrl+C`, `./sim.sh stop`

**Beklenen sonuç:** Uçak pistte hızlanır, birkaç saniyede kalkar, 40 m'ye tırmanır ve tur atmaya başlar.

## DENEMELER

1. Arm etmeden önce `mode TAKEOFF` yerine `mode MANUAL` ile `arm throttle` yap. Uçak neden kalkmıyor?
   `rc 3 1800` (gaz kanalı) yaz, ne oluyor? `rc 3 1000` ile geri al, `disarm`.
2. Simülasyon yeni açılmışken, PreArm kontrolleri bitmeden hemen `arm throttle` dene. Hangi
   `PreArm:` mesajlarını görüyorsun? Ne anlama geliyorlar?
3. `TKOFF_ALT`'ı 100 yap ve kalk. Kalkış ne kadar uzadı?
4. Gazebo arayüzü açıkken ve kapalıyken (`./sim.sh headless`) RTF'ye bak (GUI'nin sağ altı veya
   `gz topic -e -t /stats -n 1`). Fark ne?
5. `./sim.sh nogz --konsol` ile Gazebo'suz aç ve aynı kalkışı yap. ArduPilot'un kendi basit
   modeliyle Gazebo modeli arasında kalkış nasıl farklı?
6. QGroundControl'ü aç (kendiliğinden 14550'ye bağlanır). MAVProxy'den mod değiştir, QGC'de gör.

## Çözüm

- [`uygulama/sitl_elle_baslat.sh`](uygulama/sitl_elle_baslat.sh) – Bölüm A
- [`uygulama/mavproxy_komutlari.txt`](uygulama/mavproxy_komutlari.txt) – Bölüm B

```bash
dersler/02_ardupilot_sitl/uygulama/sitl_elle_baslat.sh
# veya kısayolla:  ./sim.sh --konsol
```

**Sonraki:** [Ders 3 – Python ile araca bağlanmak (pymavlink)](../03_pymavlink_telemetri/ANLATIM.md)
