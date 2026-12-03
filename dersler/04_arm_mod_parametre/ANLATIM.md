# Ders 4 – Hazırlık, parametre, mod ve arm

**Hedef:** Araca Python'dan **komut vermek** ve komutun **gerçekten uygulandığını doğrulamak**.
Uçmadan önceki her adım: uçuşa hazır mı, parametreler doğru mu, doğru modda mı, arm edildi mi?

**Süre:** ~1 saat  **Ön koşul:** Ders 3

---

## 1. Altın kural: "gönderdim" ≠ "oldu"

MAVLink'te komut göndermek bir UDP paketi atmaktır. Paket kaybolabilir, araç reddedebilir
(ör. PreArm geçmediyse arm etmez). Bu yüzden her komuttan sonra **aracın kendi söylediğine** bakarız:

| Komut | Doğrulama |
|---|---|
| Mod değiştir (`set_mode`) | Sonraki `HEARTBEAT.custom_mode` istenen mod mu? |
| Arm / disarm | `HEARTBEAT.base_mode` içindeki `MAV_MODE_FLAG_SAFETY_ARMED` biti |
| Parametre yaz | Araç yazdığı değeri `PARAM_VALUE` ile geri yollar; o değer mi? |
| Genel komut (`COMMAND_LONG`) | `COMMAND_ACK.result == MAV_RESULT_ACCEPTED` |

Gelmezse belli bir süre **tekrar dene**, süre dolarsa açık bir hatayla dur. Sessizce devam eden
betik, gerçek uçakta en tehlikeli betiktir.

## 2. Uçuşa hazır mı?

İki şeye bakıyoruz:

1. **GPS:** `GPS_RAW_INT.fix_type >= 3` (3D konum). Uçak nerede olduğunu bilmeden otonom uçamaz.
2. **PreArm:** `SYS_STATUS.onboard_control_sensors_health` içindeki `MAV_SYS_STATUS_PREARM_CHECK` biti.
   ArduPilot tüm arm kontrollerini geçtiyse bu bit 1 olur. Geçmediyse `STATUSTEXT` ile
   `PreArm: ...` diye nedenini söyler: bunu ekrana yazdır, kullanıcı ne beklediğini görsün.

SITL yeni açıldığında EKF'in (durum kestiricisi) oturması ~20-40 s sürer; bu sürede PreArm geçmez. Normal.

## 3. Parametre okuma / yazma

```python
# Oku
m.mav.param_request_read_send(sys, comp, b'TKOFF_ALT', -1)        # -1: isimle ara
msg = m.recv_match(type='PARAM_VALUE', blocking=True, timeout=5,
                   condition='PARAM_VALUE.param_id=="TKOFF_ALT"')
# Yaz
m.mav.param_set_send(sys, comp, b'TKOFF_ALT', 40.0, mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
# -> araç PARAM_VALUE ile yeni değeri yollar: 40.0 mı?
```

`condition`: başka parametrelerin PARAM_VALUE mesajları da gelebilir; sadece istediğimiz isme bakıyoruz.
Parametre isimleri en fazla 16 karakter ve **byte** (`b'...'` veya `.encode()`).

## 4. Mod değiştirmek

```python
mod_no = m.mode_mapping()['TAKEOFF']    # isim -> numara (ArduPlane: MANUAL=0, AUTO=10, RTL=11, TAKEOFF=13)
m.set_mode(mod_no)
# doğrula: HEARTBEAT.custom_mode == mod_no
```

## 5. Arm / disarm

```python
m.mav.command_long_send(sys, comp, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0,
                        1,            # param1: 1 = arm, 0 = disarm
                        0, 0, 0, 0, 0, 0)
```

Doğrulama `HEARTBEAT.base_mode & MAV_MODE_FLAG_SAFETY_ARMED`. Araç ayrıca `COMMAND_ACK` yollar;
`result` 0 değilse reddetmiştir (`STATUSTEXT`'te nedeni yazar).

**Neden arm'dan önce MANUAL?** Arm, motorun çalışmasına izin verir. TAKEOFF veya AUTO'da arm edersen
motor **hemen** tam gaz açılır. Bu derste sadece arm/disarm denediğimiz için MANUAL'de yapıyoruz:
gaz çubuğu sıfırda, hiçbir şey dönmez. (Ders 5'te bilerek TAKEOFF'ta arm edeceğiz.)

**Güvenlik notu:** Gerçek uçakta havada disarm = motor durur = uçak düşer. Disarm sadece yerde.

---

## UYGULAMA – Hazırla, ayarla, arm et

`arm_mod_param.py` adında bir betik yaz. Sırasıyla:

1. Bağlan; `GPS_RAW_INT` ve `SYS_STATUS`'u 2 Hz iste
2. **`ucusa_hazir_bekle()`**: GPS 3D fix ve PreArm biti gelene kadar bekle (en fazla 120 s);
   beklerken gelen `PreArm:` mesajlarını yazdır
3. **`param_oku()`** ile `TKOFF_ALT`'ı oku ve yazdır
4. **`param_yaz()`** ile `TKOFF_ALT`'ı `--tkoff-alt` argümanındaki değere (varsayılan 40) yaz, geri gelen
   değerle doğrula
5. **`mod_ayarla()`** ile MANUAL'e geç (HEARTBEAT ile doğrula, 10 s içinde olmazsa hata)
6. **`arm_disarm(True)`** ile arm et, 3 s bekle, **`arm_disarm(False)`** ile disarm et
7. `TKOFF_ALT`'ı eski değerine geri yaz

Fonksiyonları ayrı yaz: Ders 5, 6, 7'de aynen kullanacaksın.

**Beklenen çıktı:**
```
[HAZIRLIK] Araç hazır.
[PARAM] TKOFF_ALT = 50 m
[PARAM] TKOFF_ALT -> 40 m yazıldı ve doğrulandı
[MOD] MANUAL
   Throttle armed
[ARM] tamam
   Throttle disarmed
[DISARM] tamam
[PARAM] TKOFF_ALT eski değerine (50 m) geri alındı. Bitti.
```

## DENEMELER

1. SITL'i `./sim.sh --wipe` ile yeni açıp betiği **hemen** çalıştır. Hangi `PreArm:` mesajlarını
   görüyorsun, kaç saniyede hazır oluyor?
2. `param_yaz(m, 'TKOFF_ALTT', 40)` (yanlış isim) dene. Ne oluyor? Betiğin bunu yakalaması için ne lazım?
3. `ARMING_CHECK` parametresini oku. 0 yapmak ne demek olurdu? (Simülasyonda dene, **gerçek uçakta asla**.)
4. Arm ettikten sonra `TAKEOFF` moduna geç (Ders 5'e önden bakış). Ne oldu? Hemen `RTL` ver ve `./sim.sh stop`.
5. `m.mode_mapping()`'i yazdır. ArduPlane'in tüm modlarını ve numaralarını gör.
6. Arm reddedilsin diye bir durum yarat (ör. simülasyon açılır açılmaz arm et) ve `COMMAND_ACK.result`
   değerini yazdır. `MAV_RESULT` listesinde karşılığı ne?

## Çözüm

[`uygulama/arm_mod_param.py`](uygulama/arm_mod_param.py)

```bash
venv/bin/python dersler/04_arm_mod_parametre/uygulama/arm_mod_param.py --tkoff-alt 40
```

**Sonraki:** [Ders 5 – İlk otonom kalkış (TAKEOFF modu)](../05_ilk_kalkis/ANLATIM.md)
