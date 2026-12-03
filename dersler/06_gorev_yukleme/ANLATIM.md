# Ders 6 – Görev (waypoint) yükleme

**Hedef:** Bir uçuş görevini (waypoint listesi) programla oluşturmak, MAVLink görev protokolüyle
araca yüklemek, geri okuyup doğrulamak. Ders 7'de bu göreve bir iniş ekleyip uçuracağız.

**Süre:** ~1.5 saat  **Ön koşul:** Ders 4 (Ders 5 önerilir)

---

## 1. Görev nedir?

**AUTO** modunda ArduPilot, araca yüklenmiş bir **öğe listesini** sırayla uygular. Her öğe bir komuttur:

| Komut | Ne yapar | Önemli alanlar |
|---|---|---|
| `NAV_WAYPOINT` (16) | Bu noktaya uç | enlem, boylam, irtifa |
| `NAV_TAKEOFF` (22) | Kalk, irtifaya tırman | irtifa; param1 = asgari tırmanış pitch'i (°) |
| `NAV_LAND` (21) | Bu noktaya in | enlem, boylam (Ders 7) |
| `NAV_LOITER_UNLIM` (17) | Burada sonsuz tur at | enlem, boylam, irtifa |
| `DO_JUMP` (177) | Başka bir öğeye atla | param1 = hedef sıra, param2 = tekrar sayısı (-1 = sonsuz) |
| `DO_LAND_START` (189) | "İniş buradan başlar" işareti (Ders 7) | – |
| `DO_CHANGE_SPEED` (178) | Hızı değiştir | param2 = hız (m/s) |

`NAV_` komutları bir yere **gider**; o noktaya varınca sıradakine geçilir. `DO_` komutları bir yere gitmez,
bir **iş yapar** ve hemen sonrakine geçilir; konum alanları 0'dır.

**0. öğe her zaman home'dur.** ArduPilot onu kendi home konumuyla değiştirir, ne yazdığın önemli değil.
Görev 1. öğeden başlar.

**Varış:** Uçak bir waypoint'e `WP_RADIUS` (bizde 30 m) kadar yaklaşınca "vardı" sayılır.

## 2. Koordinatlar: pist ekseni → enlem/boylam

Görevi enlem/boylamla yazmak zordur ve pist değişince her şey bozulur. Bunun yerine noktaları
**pist eksenine göre metre** ile tanımlıyoruz: `(ileri, sağ)`. Sonra çeviriyoruz:

```python
yon = radians(PIST_YONU_DEG)                       # pistin kalkış yönü, kuzeyden saat yönünde
kuzey = ileri * cos(yon) - sag * sin(yon)           # 1) döndür: pist ekseni -> kuzey/doğu
dogu  = ileri * sin(yon) + sag * cos(yon)
dlat = degrees(kuzey / R)                           # 2) metre -> derece
dlon = degrees(dogu / (R * cos(radians(home_lat)))) #    boylam çizgileri kutba doğru daralır
```

Gazebo'daki pist kuzeye bakıyor (`PIST_YONU_DEG = 0`). Gerçek bir pistte (ör. 135°) sadece bu sabiti
değiştirirsin; bütün görev pistle birlikte döner.

**İrtifa çerçevesi:** `MAV_FRAME_GLOBAL_RELATIVE_ALT_INT` = irtifa **home'a göre** (pist seviyesi 0).
Deniz seviyesine göre (`GLOBAL_INT`) yazarsan 50 m, pistin altında bir yer olabilir!

## 3. Görev protokolü

Yükleme bir el sıkışmadır. **Araç ister, biz göndeririz:**

```
 Biz                              Araç
  ── MISSION_COUNT (7) ────────>
  <──────── MISSION_REQUEST_INT (0)
  ── MISSION_ITEM_INT (0) ─────>
  <──────── MISSION_REQUEST_INT (1)
  ── MISSION_ITEM_INT (1) ─────>
            ...
  <──────── MISSION_ACK (ACCEPTED)
```

Yani "7 öğeyi art arda gönder" **değil**; aracın istediği sıra numarasını gönder. Araç bir öğeyi
alamazsa aynısını tekrar ister. `MISSION_ACK.type` `MAV_MISSION_ACCEPTED` (0) değilse görev reddedilmiştir.

Geri okuma (indirme) tersi: `MISSION_REQUEST_LIST` → araç `MISSION_COUNT` yollar → biz her sıra için
`MISSION_REQUEST_INT` → araç `MISSION_ITEM_INT` → bitince biz `MISSION_ACK`.

`_INT` sürümlerinde enlem/boylam `derece × 1e7` tamsayıdır (Ders 3'teki gibi). Hassasiyet ~1 cm.

## 4. QGC WPL dosyası

QGroundControl ve MAVProxy (`wp load dosya.waypoints`) şu metin biçimini okur:

```
QGC WPL 110
sıra  current  frame  komut  p1 p2 p3 p4  enlem  boylam  irtifa  autocontinue
```

Alanlar TAB ile ayrılır. Görevini dosyaya yazınca QGC'de **Plan** ekranında haritada görürsün.

---

## UYGULAMA – Trafik paterni görevi

`gorev_yukle.py` adında bir betik yaz. Pistin etrafında dikdörtgen bir tur:

```
        WP3 (700, 350) <----------- WP2 (700, 0)
           |                           ^
           v                           |  tırmanış
        WP4 (-700, 350)           [  PİST  ]  <- kalkış (0, 0) = home
           |                           ^
           +------> WP5 (-700, 0) -----+     ve WP2'ye geri dön (DO_JUMP, sonsuz)
```

1. Home'u `MAV_CMD_REQUEST_MESSAGE` ile `HOME_POSITION` isteyerek al
2. `pistten_konuma()` fonksiyonunu yaz
3. Görev listesi: home, `NAV_TAKEOFF` (irtifa `--irtifa`, p1 = 12), WP2..WP5 (`NAV_WAYPOINT`),
   `DO_JUMP` (p1 = 2, p2 = -1). Hepsi `RELATIVE_ALT` çerçevesinde
4. Görev protokolüyle yükle; aracın her isteğini ekrana yaz
5. Geri oku; her öğeyi gönderdiğinle karşılaştır (komut, enlem/boylam ±1, irtifa, p1, p2) ve tablo yazdır.
   0. öğeyi (home) karşılaştırma
6. `gorev.waypoints` dosyasına QGC WPL 110 biçiminde yaz
7. **Uçurma.** Sadece yükle ve doğrula.

**Beklenen çıktı:**
```
[YÜKLEME] 7 öğe gönderildi, araç kabul etti (MISSION_ACK)

sıra komut                         enlem       boylam  irtifa    p1    p2  durum
   0 NAV_WAYPOINT            -35.3632621  149.1652374   584.1     0     0  home
   1 NAV_TAKEOFF             -35.3632621  149.1652374    50.0    12     0  OK
   2 NAV_WAYPOINT            -35.3569738  149.1652374    50.0     0     0  OK
   ...
   6 DO_JUMP                   0.0000000    0.0000000     0.0     2    -1  OK
[DOĞRULAMA] 7 öğenin hepsi araçta, gönderilenle aynı.
```

(Home'un irtifası 584 m: o deniz seviyesine göre. SITL'in varsayılan konumu Avustralya, Canberra.)

## DENEMELER

1. QGC'de **Plan > File > Open** ile `gorev.waypoints`'i aç. Haritadaki şekil beklediğin gibi mi?
2. `PIST_YONU_DEG`'i 90 yap ve tekrar yükle. QGC'de görev nasıl döndü?
3. `DO_JUMP`'ı DO komutu gibi değil, konumlu yolla (home'un enlem/boylamıyla). Geri okuyunca ne geliyor?
   (Bu dersin çözümü yazılırken bu hata gerçekten yaşandı.)
4. Görevi yükle, sonra **uçur**: Ders 4'teki fonksiyonlarla `MANUAL` → arm → `AUTO`. Uçak paterni dönüyor mu?
   (İniş yok; bitince `RTL` ve `./sim.sh stop`.) Hangi waypoint'te olduğunu `MISSION_CURRENT.seq`'ten izle.
5. Patern köşelerinde uçak ne kadar dışarı taşıyor? `WP_RADIUS`'u 10 ve 80 yapıp karşılaştır.
6. MAVProxy konsolunda `wp list` ile görevi gör, `wp load dosya` ile dosyadan yükle.

## Çözüm

[`uygulama/gorev_yukle.py`](uygulama/gorev_yukle.py)

```bash
venv/bin/python dersler/06_gorev_yukleme/uygulama/gorev_yukle.py --irtifa 50
```

**Sonraki:** [Ders 7 – Otonom kalkış ve iniş](../07_otonom_kalkis_inis/ANLATIM.md)
