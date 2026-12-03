# Ders 3 – Python ile araca bağlanmak (pymavlink) ve telemetri okumak

**Hedef:** MAVLink mesajlarının yapısını öğrenmek ve Python'dan araca bağlanıp durumunu
(mod, açı, konum, hız, GPS) okumak. Bundan sonraki bütün dersler bu temelin üstüne kurulu.

**Süre:** ~1-1.5 saat  **Ön koşul:** Ders 2, temel Python

---

## 1. MAVLink mesajı nedir?

MAVLink, araç ile yer istasyonu arasında gidip gelen küçük ikili (binary) paketlerdir. Her mesajın
bir **tipi** (adı) ve **alanları** vardır. Tam liste: https://mavlink.io/en/messages/common.html

En çok kullanacaklarımız:

| Mesaj | Ne zaman gelir | Önemli alanlar | Birim / dikkat |
|---|---|---|---|
| `HEARTBEAT` | saniyede 1, sürekli | `type`, `autopilot`, `base_mode`, `custom_mode` | Mod numarası `custom_mode`'da; arm biti `base_mode`'da |
| `ATTITUDE` | istenirse | `roll`, `pitch`, `yaw` | **radyan** |
| `GLOBAL_POSITION_INT` | istenirse | `lat`, `lon`, `relative_alt` | lat/lon **1e-7 derece**, irtifa **mm** (tamsayı!) |
| `VFR_HUD` | istenirse | `airspeed`, `groundspeed`, `throttle`, `climb` | m/s, gaz %, climb = dikey hız |
| `GPS_RAW_INT` | istenirse | `fix_type`, `satellites_visible` | fix ≥ 3 = 3D konum var |
| `SYS_STATUS` | istenirse | `voltage_battery`, sensör sağlık bitleri | mV |
| `STATUSTEXT` | olay olunca | `text` | Aracın insan dili mesajları: "PreArm: ...", "Takeoff complete" |

> **Tuzak:** `GLOBAL_POSITION_INT.lat` = `-353632621` gibi bir tamsayıdır. `/ 1e7` yapmazsan
> konumun 35 milyon derece olur. `relative_alt` mm'dir, `/ 1000` ile metre.

## 2. pymavlink ile bağlanmak

```python
from pymavlink import mavutil
m = mavutil.mavlink_connection('udpin:127.0.0.1:14551', source_system=250)
m.wait_heartbeat()                       # araç kendini tanıtana kadar bekle
print(m.target_system)                   # aracın sistem numarası (SITL: 1)
```

- **Adres:** `udpin:127.0.0.1:14551` = "bu portu **dinle**". `sim.sh`, MAVProxy'ye MAVLink'i bu porta
  yollamasını söylüyor (`--out udp:127.0.0.1:14551`). Gerçek uçakta telemetri modemi için
  `/dev/ttyUSB0` (Ubuntu) veya `/dev/tty.usbserial-...` (macOS) ve `baud=57600` yazılır.
- **source_system=250:** Bizim kimliğimiz. QGC ve MAVProxy 255 kullanır; aynı olursa karışır.

## 3. Mesaj okumak

```python
msg = m.recv_match(type='ATTITUDE', blocking=True, timeout=2)   # sadece ATTITUDE bekle
msg = m.recv_match(blocking=True, timeout=1)                    # gelen ilk mesaj, ne olursa
if msg is not None:
    print(msg.get_type(), msg.to_dict())
```

`recv_match` mesaj gelmezse `timeout` sonunda `None` döner. **Her zaman `None` kontrolü yap.**

Dikkat: `HEARTBEAT`'i sadece araç değil, MAVProxy ve QGC de gönderir. Aracınkini ayırmak için:

```python
if msg.get_srcSystem() == m.target_system and msg.type != mavutil.mavlink.MAV_TYPE_GCS:
    mod = mavutil.mode_string_v10(msg)      # 10 -> "AUTO" gibi okunabilir ad
```

## 4. Mesajları istemek

ArduPilot birçok mesajı sen istemeden göndermez (veya yavaş gönderir). İstemek için
`MAV_CMD_SET_MESSAGE_INTERVAL` komutu:

```python
m.mav.command_long_send(m.target_system, m.target_component,
                        mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                        mavutil.mavlink.MAVLINK_MSG_ID_ATTITUDE,   # hangi mesaj
                        200000,                                     # aralık: µs (200000 = 5 Hz)
                        0, 0, 0, 0, 0)
```

`COMMAND_LONG` her zaman 7 parametre alır; kullanılmayanlar 0. Bu kalıp sonraki derslerde arm,
kalkış vb. için de aynı.

## 5. Döngü kalıbı

Telemetri okuyan her programın iskeleti aynıdır:

```python
durum = {}
while calisiyor:
    msg = m.recv_match(blocking=True, timeout=1)
    if msg is None: continue
    if msg.get_type() == 'X': durum[...] = ...      # 1) gelen mesajla durumu güncelle
    ...
    if saniye_doldu: yazdir(durum)                  # 2) durumu belli aralıkla kullan
```

Mesajlar farklı hızlarda ve karışık sırada gelir. Bu yüzden "mesaj geldi -> hemen yazdır" değil,
"mesaj geldi -> durumu güncelle", "zamanı gelince -> durumu kullan" yaparız.

---

## UYGULAMA – Telemetri okuyucu

`telemetri_oku.py` adında bir betik yaz:

1. `--baglanti` (varsayılan `udpin:127.0.0.1:14551`) ve `--sure` (saniye, varsayılan 20) argümanları al
2. Bağlan, HEARTBEAT bekle, aracın sistem numarasını, araç tipini (1 = sabit kanat) ve otopilot
   tipini (3 = ArduPilot) yazdır
3. `ATTITUDE` 5 Hz, `GLOBAL_POSITION_INT` 2 Hz, `VFR_HUD` 2 Hz, `GPS_RAW_INT` 1 Hz, `SYS_STATUS` 1 Hz iste
4. Saniyede bir **tek satır** yazdır: mod, ARM/DIS, roll/pitch/yön (derece), enlem/boylam, irtifa (m),
   hava hızı, gaz %, GPS fix tipi ve uydu sayısı, batarya voltajı
5. `STATUSTEXT` gelirse hemen yazdır
6. Süre dolunca hangi mesajdan kaç tane geldiğini (en çok gelen 12 tane) yazdır

**Test:** `./sim.sh` açıkken betiği çalıştır. Sonra ayrı terminalde Ders 2'deki gibi uçağı kaldır
(veya QGC'den) ve betiğin irtifayı, hızı, modu doğru gösterdiğini gör.

**Beklenen çıktı (yerde):**
```
[BAĞLANTI] Araç bulundu: sistem=1 bileşen=0
           araç tipi=1 (1=sabit kanat)  otopilot=3 (3=ArduPilot)
[  2.0s] MANUAL  DIS  roll=   0.0° pitch=  -3.0° yön=   -0.0°  konum=(-35.363262, 149.165237) irt=  0.1m ...  GPS fix=6 uydu=10  bat=12.6V
```

(SITL'de GPS fix=6 = RTK; gerçek GPS'te genelde 3. Pitch -3°: Mini Talon yerde burnu hafif aşağı duruyor.)

## DENEMELER

1. `ATTITUDE`'u 50 Hz iste. Gerçekten 50 Hz geliyor mu? Mesaj sayılarından hesapla.
2. `/ 1e7`'yi sil. Konum ne yazıyor? `relative_alt` yerine `alt` kullan: ne değişti? (`alt` deniz seviyesine göre)
3. Betik çalışırken `./sim.sh stop` yap. Betik ne yapıyor? `recv_match` timeout'u olmasa ne olurdu?
   Bağlantı koptuğunu (5 s HEARTBEAT gelmemesi) algılayıp uyarı veren bir kontrol ekle.
4. Uçak havadayken `VFR_HUD.airspeed` ile `groundspeed`'i karşılaştır. Neden farklı? (Bu modelde hava hızı
   sensörü yok; hava hızı kestirimdir.)
5. Telemetriyi `.csv` dosyasına da yaz; uçuştan sonra irtifa-zaman grafiğini çiz (matplotlib veya tablo programı).
6. `--baglanti udpin:127.0.0.1:14550` ile bağlanmayı dene, QGC açıkken ve kapalıyken. Ne oluyor? Neden
   betikler için ayrı port (14551) kullanıyoruz?

## Çözüm

[`uygulama/telemetri_oku.py`](uygulama/telemetri_oku.py)

```bash
venv/bin/python dersler/03_pymavlink_telemetri/uygulama/telemetri_oku.py --sure 30
```

**Sonraki:** [Ders 4 – Hazırlık, parametre, mod ve arm](../04_arm_mod_parametre/ANLATIM.md)
