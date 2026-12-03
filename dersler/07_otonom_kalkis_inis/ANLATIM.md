# Ders 7 – Otonom kalkış ve iniş (final)

**Hedef:** Önceki altı dersi birleştirip uçağa **tam otonom kalkış → trafik paterni → iniş** yaptırmak,
inişin evrelerini ve onları yöneten parametreleri anlamak, uçuşu sayılarla değerlendirmek.

**Süre:** ~2 saat + denemeler  **Ön koşul:** Ders 3-6

---

## 1. İniş neden kalkıştan zor?

Kalkışta hata payı geniştir: tam gaz, burun yukarı, irtifa kazan. İnişte ise uçak **yavaş**, **alçak**
ve **enerjisini azaltırken** üç şeyi aynı anda tutturmalıdır:

- **Nokta:** pistin başında, eksenin üzerinde temas
- **Hız:** stall hızının üstünde ama gereğinden hızlı değil (pist yetmez)
- **Alçalma hızı:** temas anında küçük (≈0.3-0.5 m/s). Büyükse gövde/iniş takımı hasar görür

## 2. İnişin evreleri

```
  mansap (60 m)        final başı (40 m)                           iniş noktası
 ──────────────┐            ●━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━●──────>  pist
               │              ＼ süzülme eğimi 40/800 ≈ 2.9°        ＼
               └──────────>     ＼                    ön-flare ↓   ＼ flare  ＼ temas → koşu → disarm
                                  ＼                   (10 m)       ＼ (2 m)
```

| Evre | Ne olur | Yöneten parametreler |
|---|---|---|
| **Yaklaşma** | `DO_LAND_START`'tan sonra mansap → final başı. Pist eksenine hizalanır | görev noktaları, `WP_RADIUS` |
| **Süzülme** | Final başından iniş noktasına düz bir eğim çizilir, uçak bu çizgiyi izler | `NAV_LAND` konumu, `LAND_SLOPE_RCALC` |
| **Ön-flare** | Yere yakın, hız azaltılır | `LAND_PF_ALT`, `LAND_PF_SEC`, `LAND_PF_ARSPD` |
| **Flare** | Gaz azalır, burun kalkar, alçalma hızı `TECS_LAND_SINK`'e indirilir | `LAND_FLARE_ALT`, `LAND_FLARE_SEC`, `TECS_LAND_SINK`, `LAND_PITCH_DEG` |
| **Temas + koşu** | Teker yere değer, uçak yavaşlar | `LAND_DISARMDELAY` (kaç s sonra disarm) |

**Flare** şu iki koşuldan **önce gerçekleşen** ile başlar: yere `LAND_FLARE_ALT` metre kala **veya**
temasa `LAND_FLARE_SEC` saniye kala.

**TECS** (Total Energy Control System): ArduPlane'in hız ve irtifayı birlikte yöneten kontrolcüsü.
Gaz ile toplam enerjiyi (hız + irtifa), pitch ile ikisi arasındaki dağılımı ayarlar. Bu modelde
**hava hızı sensörü yok** (`ARSPD_TYPE=0`); bu yüzden yaklaşma hızını `TECS_LAND_ARSPD` değil,
**sabit gaz** `TECS_LAND_THR` belirler.

## 3. DO_LAND_START ve RTL_AUTOLAND

Görevin ortasına koyduğumuz `DO_LAND_START` bir yere gitmez; "**iniş dizisi buradan başlar**" diye
işaret koyar. Uçuş sırasında bir sorun olur da RTL'e geçilirse (`RTL_AUTOLAND = 2`), uçak eve gidip
tur atmak yerine doğrudan bu işarete atlar ve **inişi otomatik yapar**. Yarışmada ve gerçek uçuşta
bu bir güvenlik ağıdır.

## 4. Bizim ayarlar nasıl bulundu?

`params/minitalon_egitim.param`'daki iniş değerleri Golden-Hawks-UAV projesinde deneme uçuşlarıyla bulundu.
Her denemede **tek bir şey** değiştirildi ve temas alçalma hızı ölçüldü:

| Deneme | Değişiklik | Temas alçalması | Ne öğrenildi |
|---|---|---|---|
| 1 | başlangıç (`mini_talon_vtail.param`) | ~3.7 m/s | V-kuyruk komutları doyuyor (`MIXING_GAIN` 0.5) |
| 2 | `MIXING_GAIN 1.0` | 2.5 | Kuyruk tam açıldı ama döngü kazancı 2 katına çıktı → salınım |
| 3 | pitch PID'leri yarıya | 1.3 (ama flare'de 4.3) | Gaz 0'a inince modelde gerçek dışı pitch sıçraması |
| 4 | `THR_MIN 12` + `LAND_OPTIONS 1` | 2.5 | Sıçrama gitti; ani gaz düşüşü burnu düşürüyor |
| 5 | `LAND_THR_SLEW 20` | 2.0 | Yaklaşma hızı çok düşük (11.7 m/s), kuyruk etkisiz |
| 6 | `TECS_LAND_THR 55` | **~1.5-1.75** | Yaklaşma 13.4 m/s → en iyi sonuç (bugünkü ayar) |
| 7 | `LAND_FLARE_ALT 3`, `LAND_FLARE_SEC 2.5` | 2.3 | Erken flare daha kötü → geri alındı |

Kalan sınır modelin kendisi: Gazebo'daki Mini Talon'un motoru gerçekçi olmayacak kadar güçlü ve gaz
değişimleri büyük pitch momenti yaratıyor. Yani **mevcut ayarla iniş, sert iniş sınırının (1.5 m/s)
tam üzerinde.** Bu dersin denemelerindeki asıl meydan okuma bu.

---

## UYGULAMA – Otonom kalkış-iniş

`kalkis_inis.py` adında bir betik yaz. Önceki derslerin fonksiyonlarını kullan:

1. **Bağlan** (Ders 3): `GLOBAL_POSITION_INT` ve `VFR_HUD`'u **10 Hz** iste (temas anını kaçırmamak için)
2. **Hazırlan** (Ders 4): GPS + PreArm bekle, home'u al
3. **Görev** (Ders 6), pist 1500 m, home pistin ortasında, irtifalar home'a göre:

   | Sıra | Komut | (ileri, sağ) m | İrtifa |
   |---|---|---|---|
   | 0 | home | – | – |
   | 1 | `NAV_TAKEOFF` (p1 = 12) | (0, 0) | `--irtifa` (50) |
   | 2 | `NAV_WAYPOINT` – tırmanış | (700, 0) | 50 |
   | 3 | `NAV_WAYPOINT` – sağa dönüş | (700, 350) | 60 |
   | 4 | `DO_LAND_START` | (700, 350) | – |
   | 5 | `NAV_WAYPOINT` – mansap sonu | (-1100, 350) | 60 |
   | 6 | `NAV_WAYPOINT` – final başı | (-1100, 0) | 40 |
   | 7 | `NAV_LAND` | (-300, 0) | 0 |

   Yükle, doğrula, `MISSION_SET_CURRENT` ile 1. öğeden başlat
4. **Kalk:** `MANUAL` → arm → `AUTO` (AUTO + arm = `NAV_TAKEOFF` başlar)
5. **İzle** (saniyede bir satır + CSV): mod, arm, irtifa, hava/yer hızı, gaz, WP, pist eksenine göre konum
   (`konumdan_piste()`: `pistten_konuma`'nın tersi). Olaylar:
   - irtifa ≥ %90 hedef → **kalkış tamam**
   - `MISSION_CURRENT.seq` = NAV_LAND'in sırası → **iniş başladı**
   - iniş başladıktan sonra irtifa < 3 m iken **en büyük alçalma hızını** tut (`-VFR_HUD.climb`)
   - irtifa < 0.5 m → **temas**;  kalkıştan sonra disarm → **uçuş bitti**
6. **Rapor:** kalkış başarılı mı; iniş başarılı mı = disarm oldu **ve** pist içinde (±750 m, ±50 m)
   **ve** son 3 m'de alçalma ≤ 1.5 m/s; duruş noktası; süre. Çıkış kodu: başarılı 0, değilse 2

`Ctrl+C` ile betiği durdurursan uçak **uçmaya devam eder** (görev araçta, betikte değil!). Bunu
kullanıcıya söyle.

**Çalıştır** (her seferinde simülasyonu yeni aç):

```bash
./sim.sh
venv/bin/python dersler/07_otonom_kalkis_inis/uygulama/kalkis_inis.py
```

**Beklenen sonuç** (~4.5 dk). Gazebo'da kalkışı, sağa dönüşü, mansabı, finali ve teker koyuşu izle:

```
[OLAY] Kalkış tamam: 45.2 m, 8 s
   >> Mission: 4 LandStart
   >> Mission: 7 Land
[OLAY] İniş yaklaşması başladı (NAV_LAND aktif)
   >> Landing glide slope 2.9 degrees
   >> Flare 1.9m sink=0.67 speed=13.4 dist=48.8
[OLAY] Yere temas (~271 s)
   >> Auto disarmed
================ UÇUŞ RAPORU ================
Kalkış : BAŞARILI  (hedef 50 m, en yüksek 60.1 m, 8 s'de)
İniş   : BAŞARISIZ  (pist içinde=True, son 3 m'de en büyük alçalma 1.52 m/s, sınır 1.5 m/s -> SERT İNİŞ)
Duruş  : pist ekseninde -327.7 m ileri, -0.0 m sağ (iniş noktasından -27.7 m ileride)
```

Evet, "BAŞARISIZ": uçak pistin ortasına, eksenden sapmadan indi ama temas alçalması sınırın hemen
üstünde (bkz. bölüm 4). Senin işin bunu iyileştirmek. ↓

## DENEMELER

**Ana meydan okuma: inişi BAŞARILI yap** (son 3 m'de alçalma ≤ 1.5 m/s, pist içinde).
Kurallar: her denemede **tek** parametre değiştir, her denemeden önce `./sim.sh --wipe`, parametreyi
betikten `param_yaz` ile (arm'dan önce) ya da `params/minitalon_egitim.param`'dan değiştir, sonucu
tabloya yaz (bölüm 4'teki gibi). Başlangıç fikirleri:

1. `TECS_LAND_SINK` (0.3): flare'de hedef alçalma. 0.2 yapınca ne oluyor?
2. `LAND_FLARE_ALT` / `LAND_FLARE_SEC`: deneme 7 erken flare'i denedi; ya daha geç (1.5 m / 1 s)?
3. `TECS_LAND_THR` (55): 50 ve 60. Yaklaşma hızı (`hava`) ve temas nasıl değişti?
4. `LAND_PITCH_DEG` (1): flare sonrası asgari pitch. 3-5 yap.
5. Final eğimini değiştir: `FINAL_BASI_WP` irtifasını 30 veya 50 yap (eğim 2.1° / 3.6°).
6. `ARSPD_TYPE 100` (SITL sanal hava hızı sensörü) yap; artık `TECS_LAND_ARSPD` (13) devreye girer.
   İniş nasıl değişti? (Gerçek uçakta hava hızı sensörü neden önemli?)

**Diğer denemeler:**

7. **Güvenlik ağı:** Uçak mansaptayken (WP=3) QGC'den veya MAVProxy'den `RTL` ver. `RTL_AUTOLAND=2`
   sayesinde ne oluyor? Sonra `RTL_AUTOLAND 0` yapıp tekrarla.
8. İniş noktasını `(-500, 0)` yap. Uçak pist içinde kalıyor mu? Duruş noktası iniş noktasından ne kadar ileride?
9. `PIST_YONU_DEG`'i 90 yap: uçak hangi yöne kalkıp iniyor? Gazebo pisti kuzeye bakıyor; neden bu
   simülasyonda yanlış ama gerçek bir pistte doğru ayar olabilir?
10. CSV'den irtifa, hava hızı ve gazı zamana göre çiz; son 30 s'yi büyüt. Flare'in başladığı anı ve
    gazın azalışını grafikte göster.
11. Görev bittikten sonra uçağı yeniden kaldırıp ikinci bir tur + iniş yaptıran bir "dokun-kalk"
    (touch-and-go) görevi tasarla.

## Çözüm

[`uygulama/kalkis_inis.py`](uygulama/kalkis_inis.py)

```bash
./sim.sh
venv/bin/python dersler/07_otonom_kalkis_inis/uygulama/kalkis_inis.py --irtifa 50
# telemetri: loglar/ucus_YYYYMMDD_HHMMSS.csv
./sim.sh stop
```

Tebrikler: Gazebo'da bir dünyadan başlayıp kendi yazdığın kodla otonom kalkış ve iniş yaptın.
Buradan sonra: [Golden-Hawks-UAV](https://github.com/yusufmervan19/Golden-Hawks-UAV) projesindeki
kamikaze görevi, YKİ (yer kontrol istasyonu) ve kamera işleri.
