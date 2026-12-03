# Ders 5 – İlk otonom kalkış (TAKEOFF modu)

**Hedef:** Sabit kanatlı bir uçağın kalkışının fiziğini ve ArduPlane'in kalkışı nasıl yönettiğini
anlamak; Python'dan otonom kalkış yaptırıp kalkışı **ölçmek**.

**Süre:** ~1-1.5 saat  **Ön koşul:** Ders 4

---

## 1. Sabit kanat kalkışı nasıl olur?

Multikopter yerinde yükselir. Sabit kanat **yükselemez**: önce kanadın yeterli kaldırma kuvveti üreteceği
hıza kadar pistte hızlanmalıdır. Kaldırma kuvveti yaklaşık olarak:

```
L = ½ · ρ · V² · S · C_L        (ρ hava yoğunluğu, V hava hızı, S kanat alanı, C_L kaldırma katsayısı)
```

Hız 2 katına çıkınca kaldırma 4 katına çıkar. Bu yüzden kalkış dört evredir:

```
  1) Yer koşusu        2) Rotasyon            3) Tırmanış              4) Düzleşme
  gaz tam, burun       hız yeterli ->         burun yukarı, tam gaz,   hedef irtifaya yakın
  hafif yukarı         burun kalkar           kanatlar düz (alçakta)   pitch azalır, tur başlar
  ─────────────────>   ───────/               ────────/                ──────────────────
```

## 2. ArduPlane'in kalkış parametreleri

Hepsi `params/minitalon_egitim.param`'da açıklamalı. En önemlileri:

| Parametre | Bizdeki değer | Anlamı |
|---|---|---|
| `TKOFF_ALT` | 50 | TAKEOFF modunda hedef irtifa (m) |
| `TKOFF_DIST` | 200 | Kalkıştan sonra bu kadar ileride tur at (m) |
| `TKOFF_THR_MAX` | 100 | Kalkışta azami gaz (%) |
| `TKOFF_THR_MINACC` | 0 | Gazı açmak için gereken ivme. 0 = arm anında aç (pist kalkışı). El atışında ~15 m/s² |
| `TKOFF_ROTATE_SPD` | 11 | Bu hıza (m/s) kadar burun `TKOFF_GND_PITCH`'te tutulur, sonra kalkılır |
| `TKOFF_LVL_ALT` | 10 | Bu irtifanın altında kanatlar düz tutulur (kanat ucu yere sürtmesin) |
| `TKOFF_LVL_PITCH` | 15 | Tırmanış pitch hedefi (°). Ölçülen pitch kısa süre bunu aşabilir |

**TAKEOFF modu** bunları kullanır: arm edildiğin anki burun yönünde kalkar, `TKOFF_ALT`'a tırmanır,
`TKOFF_DIST` ileride tur atar. Görev (waypoint) gerekmez. Ders 7'de AUTO modunda görevdeki
`NAV_TAKEOFF` komutuyla kalkacağız; mantık aynı.

**Sıra:** `mode TAKEOFF` → `arm`. Arm anında gaz açılır. Ters sırada (önce arm, sonra mod) da olur ama
yanlışlıkla başka modda arm etmek riskli.

## 3. Kalkışı ölçmek

"Kalktı mı?" sorusunu sayılarla cevaplayalım:

- **Yerden kesme anı:** `relative_alt` ilk kez 1 m'yi geçtiğinde zaman ve yer hızı
- **Hedef irtifaya varış:** `relative_alt ≥ 0.95 × TKOFF_ALT` olduğunda zaman
- **En büyük pitch:** tırmanışta burun ne kadar kalktı (`ATTITUDE.pitch`)
- **Kalkış mesafesi:** başlangıç ile hedef irtifaya varış noktası arası yatay mesafe

İki GPS noktası arası mesafe (birkaç km için düz-dünya yaklaşımı yeterli):

```python
kuzey = radians(lat2 - lat1) * R
dogu  = radians(lon2 - lon1) * R * cos(radians(lat1))     # boylam çizgileri kutba doğru daralır
mesafe = hypot(kuzey, dogu)                               # R = 6378137 m
```

---

## UYGULAMA – Otonom kalkış ve kalkış raporu

`takeoff_modu.py` adında bir betik yaz:

1. Ders 4'teki `baglan`, `ucusa_hazir_bekle`, `param_yaz`, `mod_ayarla`, `arm_et` fonksiyonlarını kullan
   (bağlanırken `GLOBAL_POSITION_INT`, `VFR_HUD`, `ATTITUDE`'u da 4 Hz iste)
2. `TKOFF_ALT`'ı `--irtifa` argümanına (varsayılan 40) ayarla
3. `TAKEOFF` moduna geç, arm et
4. **`kalkisi_izle()`**: saniyede bir mod, irtifa, yer hızı, pitch, gaz yazdır; yerden kesme anını ve hedef
   irtifaya varışı `[OLAY]` olarak yazdır; en büyük pitch'i tut. 90 s'de hedef irtifaya ulaşılamazsa hata ver.
5. Kalkış raporunu yazdır: yerden kesme süresi ve hızı, hedef irtifaya varış süresi, en büyük pitch, kalkış mesafesi
6. 5 s bekle, `RTL` ver ve "iniş Ders 7'de" diye bitir

**Önce simülasyonu yeni aç** (önceki uçuştan kalan uçak havada/pist dışında olmasın): `./sim.sh`

**Beklenen sonuç (Mini Talon, 40 m):**
```
[OLAY] Yerden kesti: 1.0 s, yer hızı 22.8 m/s
[OLAY] Hedef irtifaya ulaştı: 38.2 m, 6.1 s
=========== KALKIŞ RAPORU ===========
Yerden kesme      : 1.0 s'de, 22.8 m/s yer hızıyla
Hedef irtifa      : 40 m'ye 6.1 s'de ulaşıldı
En büyük pitch    : 20.0°
Kalkış mesafesi   : başlangıçtan 129 m
```

> Gerçek bir Mini Talon'a göre bu kalkış **çok** kısa: Gazebo modelinin motoru gerçekçi olmayacak kadar
> güçlü (kalkışta ~4 g). Bu, simülasyonların sınırlarına iyi bir örnek: sayılar modelin kalitesi kadar
> doğrudur. Ders 7'de inişi de bu yüzden zorlaştırıyor.

## DENEMELER

1. `TKOFF_LVL_PITCH`'i 5 ve 25 yap (betikten `param_yaz` ile). Kalkış süresi ve mesafesi nasıl değişti?
2. `TKOFF_THR_MAX`'ı 50 yap. Uçak kalkabiliyor mu? Kalkış mesafesi ne oldu?
3. `TKOFF_ROTATE_SPD`'yi 20 yap. Yer koşusu nasıl değişti?
4. `TKOFF_THR_MINACC`'ı 15 yap ve arm et. Uçak neden kalkmıyor? (El atışı için olan bu ayar pistte ne demek?)
5. Arm etmeden önce Gazebo'da uçağı pist yönünden 90° çevir (GUI'de seç, döndürme aracı) ve kalk.
   Hangi yöne kalkıyor? Gerçek pistte bu neden önemli?
6. Kalkış süresince irtifa ve yer hızını CSV'ye yazıp grafiğini çiz. Dört evreyi grafikte göster.

## Çözüm

[`uygulama/takeoff_modu.py`](uygulama/takeoff_modu.py)

```bash
./sim.sh
venv/bin/python dersler/05_ilk_kalkis/uygulama/takeoff_modu.py --irtifa 40
./sim.sh stop
```

**Sonraki:** [Ders 6 – Görev (waypoint) yükleme](../06_gorev_yukleme/ANLATIM.md)
