# Ders 1 – Gazebo'yu tanıma

**Hedef:** Gazebo'nun ne olduğunu, bir "dünya"nın nasıl tarif edildiğini (SDF) ve çalışan bir
simülasyona komut satırından nasıl bakıldığını öğrenmek. Dersin sonunda kendi dünyanı yazıp
çalıştıracaksın.

**Süre:** ~1 saat  **Ön koşul:** Kurulum bitti (ana README), `gz sim --versions` 8.x yazıyor.

---

## 1. Gazebo nedir, biz ne için kullanıyoruz?

Gazebo bir **fizik simülatörü**. Bir dünyayı (zemin, ışık, nesneler, robotlar) belleğinde tutar ve
her adımda (bizim ayarımızda 1 ms) fizik kurallarını uygular: yerçekimi, çarpışma, sürtünme, motor
itkisi, kanat kaldırma kuvveti...

Biz Gazebo'yu **uçağın gövdesi ve havası** olarak kullanıyoruz. Uçağın beyni (otopilot) ise ArduPilot.
İkisi şöyle konuşur (Ders 2'de ayrıntısı var):

```
 ArduPilot SITL  ── servo/motor komutları ──>  Gazebo (Mini Talon modeli)
  (otopilot)     <── IMU, GPS, konum, hız ───    (fizik)
```

Gazebo iki parçadan oluşur:

| Parça | Komut | Görevi |
|---|---|---|
| **Sunucu** (server) | `gz sim -s` | Fiziği hesaplar. Ekran yok. Asıl iş burada. |
| **Arayüz** (GUI) | `gz sim -g` | Sunucudaki dünyayı çizer, fareyle gezersin. |

`gz sim dunya.sdf` ikisini birlikte açar. **macOS'ta bu çalışmaz:** sunucuyu ve arayüzü iki ayrı
terminalde açman gerekir (`-s` ve `-g`). Ubuntu'da ikisi de olur.

Yararlı bayraklar: `-r` (açılır açılmaz çalıştır, yoksa duraklatılmış başlar), `-v 4` (ayrıntılı log).

## 2. Dünya dosyası: SDF

Gazebo dünyaları **SDF** (Simulation Description Format) adlı XML dosyalarıyla tarif edilir.
İskelet şöyledir:

```xml
<sdf version="1.9">
  <world name="dunyanin_adi">
    <physics .../>            <!-- adım süresi, hız -->
    <plugin .../>             <!-- dünya sistemleri: fizik, sahne yayını, kullanıcı komutları -->
    <light .../>              <!-- güneş -->
    <model name="...">        <!-- her nesne bir model -->
      <static>true</static>   <!-- hareket etmez (zemin, pist, bina) -->
      <pose>x y z roll pitch yaw</pose>
      <link name="link">      <!-- modelin katı parçası -->
        <inertial>...</inertial>     <!-- kütle ve eylemsizlik (dinamik nesnede şart) -->
        <collision>...</collision>   <!-- fiziğin gördüğü şekil -->
        <visual>...</visual>         <!-- ekranda görünen şekil -->
      </link>
    </model>
  </world>
</sdf>
```

Önemli noktalar:

- **Koordinatlar:** Gazebo'da `x = doğu`, `y = kuzey`, `z = yukarı` (ENU). Açılar radyan.
  Dikkat: ArduPilot ise NED kullanır (kuzey, doğu, **aşağı**). Ders 6'da bu farkı göreceksin.
- **collision ve visual ayrıdır.** Fizik sadece collision'a bakar. Görünüşü güzel ama collision'ı
  olmayan bir pist, uçağın içinden düşmesine yol açar.
- **static** olmayan her modelin `<inertial>` (kütle + eylemsizlik) değeri olmalı, yoksa fizik saçmalar.
- Modeller dosyaya gömülebilir (bizim yaptığımız gibi) veya `<include><uri>model://ad</uri></include>`
  ile başka klasörden çağrılabilir. Mini Talon uçağı böyle çağrılıyor.

## 3. Çalışan simülasyona komut satırından bakmak

Gazebo'nun içindeki her şey **topic** (konu, sürekli yayın) ve **service** (soru-cevap) üzerinden
konuşur. GUI de sunucuyla bunlarla konuşur. Biz de aynısını yapabiliriz:

```bash
gz topic -l                                  # tüm topic'leri listele
gz topic -e -t /clock -n 1                   # simülasyon saatini bir kez yazdır
gz topic -e -t /world/ilk_dunya/stats -n 1   # gerçek zaman oranı (RTF) dahil istatistik
gz model --list                              # dünyadaki modeller
gz model -m kure -p                          # 'kure' modelinin konumu (pose)
gz service -l                                # tüm servisler
```

**RTF (Real Time Factor):** simülasyon saatinin gerçek saate oranı. 1.0 = gerçek zamanlı,
0.5 = yarı hızda. Bilgisayar yetişemezse düşer. ArduPilot ile birlikte çalışırken RTF düşük olsa da
uçuş bozulmaz, sadece yavaşlar (ArduPilot Gazebo'yu "lockstep" ile bekler).

Bir servisle modeli taşımak (ışınlamak):

```bash
gz service -s /world/ilk_dunya/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean \
  --timeout 2000 --req 'name: "kure", position: {x: 0, y: 10, z: 30}'
```

Simülasyonu duraklatmak / devam ettirmek:

```bash
gz service -s /world/ilk_dunya/control --reqtype gz.msgs.WorldControl --reptype gz.msgs.Boolean \
  --timeout 2000 --req 'pause: true'      # devam: 'pause: false'
```

## 4. Hazır örnekle ısınma

```bash
source ortam.sh
# Ubuntu:
gz sim shapes.sdf
# macOS (iki terminal):
gz sim -s shapes.sdf          # terminal 1
gz sim -g                     # terminal 2
```

Arayüzde: sol üstteki ▶ ile başlat. Sağdaki **Entity Tree**'de modelleri gör. Bir modele tıkla,
**Component Inspector**'da konumunu ve özelliklerini gör. Fareyle: sol tık sürükle = döndür,
sağ tık sürükle = yakınlaş, orta tık = kaydır.

Sonra projemizin pist dünyasını aç (uçak Mini Talon burada):

```bash
gz sim -s -r vtail_runway.sdf      # (Ubuntu'da -s'siz de olur)
gz sim -g
```

Uçak pistte duruyor ama kımıldamıyor: otopilotu (ArduPilot) henüz bağlamadık. Ders 2'nin konusu.
`kaynaklar/SITL_Models/Gazebo/models/mini_talon_vtail/model.sdf` dosyasını aç ve
`ArduPilotPlugin` bölümüne bak: hangi eklem (joint) hangi servo kanalına bağlı, orada yazıyor.

---

## UYGULAMA – Kendi dünyanı yaz

`ilk_dunya.sdf` adında bir dünya dosyası yaz. İçinde şunlar olsun:

1. Dünya adı `ilk_dunya`, 1 ms fizik adımı, `Physics`, `UserCommands`, `SceneBroadcaster` sistemleri
2. Bir güneş (directional light) ve sonsuz bir zemin düzlemi (yeşil)
3. **Pist:** 200 m uzun, 20 m geniş, 0.1 m kalın, gri, sabit (static) bir kutu. **Kuzey-güney
   yönünde** uzansın (ipucu: kutunun uzun kenarı x'te; yaw ile döndür)
4. **Düşen küre:** 0.5 m yarıçaplı, 1 kg, kırmızı. Pistin üzerinde 10 m yükseklikten başlasın
5. **Kutu:** 1 m'lik, 2 kg, mavi küp, pistin üzerinde dursun

Sonra:

- Dünyayı `-r` ile aç. Küre düşüp pistin üzerinde durmalı.
- `gz model -m kure -p` ile kürenin son yüksekliğini oku. **Kaç çıkmalı? Neden?** (ipucu: pistin
  kalınlığı ve kürenin yarıçapı)
- `set_pose` servisiyle küreyi 30 m'ye ışınla ve tekrar düşüşünü izle.

**Beklenen sonuç:** küre ~0.6 m'de durur (pistin üst yüzü 0.1 m + yarıçap 0.5 m).

## DENEMELER

Her denemeden önce ne olacağını tahmin et, sonra dene.

1. `<gravity>0 0 -1.62</gravity>` yap (Ay). Küre kaç saniyede düşüyor? Dünya'dakiyle karşılaştır.
   (Serbest düşüş: t = √(2h/g))
2. Kürenin `<collision>` bloğunu sil, `<visual>` kalsın. Ne oldu? Uçak modellerinde bunun karşılığı ne olurdu?
3. Pistin `<static>true</static>` satırını sil (ve inertial ekleme). Ne oldu?
4. `max_step_size`'ı 0.01 yap. RTF ve düşüş nasıl değişti? Uçak simülasyonunda neden küçük adım isteriz?
5. GUI'de **Plugins (⋮) > Resource Spawner** ile Fuel'den hazır bir model ekle (ör. bir ağaç).
6. Kürenin `<pose>`'una `0 10 10 0 0 0` yerine `5 10 10 0 0 0` yaz ve `y` ile `x`'in hangi yön
   olduğunu GUI'de doğrula (pist kuzeye bakıyor).

## Çözüm

[`uygulama/ilk_dunya.sdf`](uygulama/ilk_dunya.sdf) – önce kendin yaz, takılırsan bak.

```bash
source ortam.sh
gz sim -r ilk_dunya.sdf                         # Ubuntu
gz sim -s -r ilk_dunya.sdf  &&  gz sim -g       # macOS (iki ayrı terminal)
```

**Sonraki:** [Ders 2 – ArduPilot SITL ve MAVProxy](../02_ardupilot_sitl/ANLATIM.md)
