#!/usr/bin/env python3
"""
Ders 6 – Uygulama çözümü: pist etrafında bir trafik paterni görevi oluştur, araca yükle,
geri oku, doğrula ve QGroundControl'ün açabileceği bir .waypoints dosyasına kaydet.

Ne yapar?
  1. Home (ev) konumunu araçtan ister.
  2. Pist eksenine göre (ileri, sağ) metre ile tanımlanan noktaları enlem/boylama çevirir.
  3. MAVLink görev protokolüyle yükler: COUNT -> (araç ister) REQUEST_INT -> ITEM_INT ... -> ACK
  4. Görevi araçtan tek tek geri okur ve gönderdiğimizle karşılaştırır.
  5. gorev.waypoints dosyasına yazar (QGC: Plan > File > Open ile açılır).
  UÇURMAZ. Uçuş Ders 7'de.

Görev (üstten bakış, pist kuzeye bakıyor):

        WP3 (700, 350) <----------- WP2 (700, 0)
           |                           ^
           v                           |  tırmanış
        WP4 (-700, 350)           [  PİST  ]  <- kalkış (0, 0) = home
           |                           ^
           +------> WP5 (-700, 0) -----+     (sonra tekrar WP2'ye: Ders 7'de buraya iniş eklenecek)

Kullanım (simülasyon açıkken):
  venv/bin/python dersler/06_gorev_yukleme/uygulama/gorev_yukle.py [--irtifa 50]
"""
import argparse
import math
import os
import time

from pymavlink import mavutil

C = mavutil.mavlink
PIST_YONU_DEG = 0.0          # pistin kalkış yönü (kuzeyden saat yönünde). Gazebo pisti: kuzey
DUNYA_YARICAPI_M = 6378137.0


def baglan(adres):
    m = mavutil.mavlink_connection(adres, source_system=250)
    print(f"[BAĞLANTI] {adres} bekleniyor...")
    if m.wait_heartbeat(timeout=30) is None:
        raise SystemExit("HEARTBEAT gelmedi. Simülasyon açık mı? (./sim.sh)")
    return m


def home_al(m):
    """HOME_POSITION mesajını iste; (enlem, boylam) döndür."""
    for _ in range(10):
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_REQUEST_MESSAGE, 0,
                                C.MAVLINK_MSG_ID_HOME_POSITION, 0, 0, 0, 0, 0, 0)
        msg = m.recv_match(type='HOME_POSITION', blocking=True, timeout=2)
        if msg:
            return msg.latitude / 1e7, msg.longitude / 1e7
    raise SystemExit("Home alınamadı. GPS kilidi var mı? (birkaç saniye bekleyip tekrar dene)")


def pistten_konuma(home_lat, home_lon, ileri_m, sag_m):
    """Pist eksenindeki (ileri, sağ) metre ofsetini enlem/boylama çevirir."""
    yon = math.radians(PIST_YONU_DEG)
    # 1) pist ekseninden kuzey/doğu bileşenlerine döndür
    kuzey = ileri_m * math.cos(yon) - sag_m * math.sin(yon)
    dogu = ileri_m * math.sin(yon) + sag_m * math.cos(yon)
    # 2) metreyi dereceye çevir. Boylam çizgileri kutba doğru daralır -> cos(enlem)
    dlat = math.degrees(kuzey / DUNYA_YARICAPI_M)
    dlon = math.degrees(dogu / (DUNYA_YARICAPI_M * math.cos(math.radians(home_lat))))
    return home_lat + dlat, home_lon + dlon


def gorev_olustur(home_lat, home_lon, irtifa):
    REL = C.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT       # irtifa home'a göre

    def oge(komut, ileri, sag, alt, p1=0.0, p2=0.0):
        lat, lon = pistten_konuma(home_lat, home_lon, ileri, sag)
        return dict(komut=komut, frame=REL, lat=lat, lon=lon, alt=float(alt), p1=float(p1), p2=float(p2))

    def do_oge(komut, p1=0.0, p2=0.0):
        # "DO_" komutları bir yere gitmez, bir iş yapar -> konumu yok (0)
        return dict(komut=komut, frame=REL, lat=0.0, lon=0.0, alt=0.0, p1=float(p1), p2=float(p2))

    return [
        oge(C.MAV_CMD_NAV_WAYPOINT, 0, 0, 0),              # 0: home (ArduPilot üzerine yazar)
        oge(C.MAV_CMD_NAV_TAKEOFF, 0, 0, irtifa, p1=12),   # 1: kalkış, p1 = asgari tırmanış pitch'i
        oge(C.MAV_CMD_NAV_WAYPOINT, 700, 0, irtifa),       # 2: pist ekseninde tırmanış
        oge(C.MAV_CMD_NAV_WAYPOINT, 700, 350, irtifa),     # 3: sağa dönüş
        oge(C.MAV_CMD_NAV_WAYPOINT, -700, 350, irtifa),    # 4: mansap (downwind)
        oge(C.MAV_CMD_NAV_WAYPOINT, -700, 0, irtifa),      # 5: pist ekseni hizası
        do_oge(C.MAV_CMD_DO_JUMP, p1=2, p2=-1),            # 6: WP2'ye atla. p1 = hedef sıra, p2 = tekrar (-1 = sonsuz)
    ]


def gorev_yukle(m, ogeler):
    """Görev protokolü: biz sayıyı söyleriz, araç her öğeyi sırayla İSTER, biz göndeririz."""
    m.mav.mission_count_send(m.target_system, m.target_component, len(ogeler), C.MAV_MISSION_TYPE_MISSION)
    while True:
        msg = m.recv_match(type=['MISSION_REQUEST_INT', 'MISSION_REQUEST', 'MISSION_ACK'],
                           blocking=True, timeout=5)
        if msg is None:
            raise SystemExit("Yükleme zaman aşımı (araç öğe istemedi)")
        if msg.get_type() == 'MISSION_ACK':
            if msg.type != C.MAV_MISSION_ACCEPTED:
                raise SystemExit(f"Görev reddedildi, hata kodu {msg.type}")
            print(f"[YÜKLEME] {len(ogeler)} öğe gönderildi, araç kabul etti (MISSION_ACK)")
            return
        o = ogeler[msg.seq]
        print(f"   araç {msg.seq}. öğeyi istedi -> gönderiliyor")
        m.mav.mission_item_int_send(
            m.target_system, m.target_component, msg.seq, o['frame'], o['komut'],
            0, 1,                                   # current=0, autocontinue=1
            o['p1'], o['p2'], 0, 0,
            int(o['lat'] * 1e7), int(o['lon'] * 1e7), o['alt'],   # INT: derece * 1e7
            C.MAV_MISSION_TYPE_MISSION)


def gorev_indir(m):
    """Araçtaki görevi tek tek iste ve liste olarak döndür."""
    m.mav.mission_request_list_send(m.target_system, m.target_component, C.MAV_MISSION_TYPE_MISSION)
    cevap = m.recv_match(type='MISSION_COUNT', blocking=True, timeout=5)
    if cevap is None:
        raise SystemExit("MISSION_COUNT gelmedi")
    ogeler = []
    for seq in range(cevap.count):
        m.mav.mission_request_int_send(m.target_system, m.target_component, seq, C.MAV_MISSION_TYPE_MISSION)
        msg = m.recv_match(type='MISSION_ITEM_INT', blocking=True, timeout=5,
                           condition=f'MISSION_ITEM_INT.seq=={seq}')
        if msg is None:
            raise SystemExit(f"{seq}. öğe okunamadı")
        ogeler.append(msg)
    # Okuma bitti -> araca ACK gönder (yoksa araç bir süre "indirme sürüyor" sanar)
    m.mav.mission_ack_send(m.target_system, m.target_component, C.MAV_MISSION_ACCEPTED,
                           C.MAV_MISSION_TYPE_MISSION)
    return ogeler


def waypoints_dosyasi_yaz(yol, okunan):
    """QGC WPL 110 biçimi: QGroundControl ve MAVProxy (wp load) açabilir."""
    with open(yol, 'w') as f:
        f.write("QGC WPL 110\n")
        for o in okunan:
            f.write(f"{o.seq}\t{1 if o.seq == 0 else 0}\t{o.frame}\t{o.command}\t"
                    f"{o.param1}\t{o.param2}\t{o.param3}\t{o.param4}\t"
                    f"{o.x / 1e7:.7f}\t{o.y / 1e7:.7f}\t{o.z:.2f}\t{o.autocontinue}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    ap.add_argument('--irtifa', type=float, default=50)
    ap.add_argument('--dosya', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gorev.waypoints'))
    args = ap.parse_args()

    m = baglan(args.baglanti)
    home_lat, home_lon = home_al(m)
    print(f"[HOME] {home_lat:.7f}, {home_lon:.7f}")

    gonderilen = gorev_olustur(home_lat, home_lon, args.irtifa)
    gorev_yukle(m, gonderilen)
    time.sleep(0.5)
    okunan = gorev_indir(m)

    # Doğrulama: komut aynı mı, konum ~1 cm içinde mi, irtifa aynı mı?
    # (0. öğe home: ArduPilot onu kendi home'uyla değiştirir, karşılaştırmayız)
    print(f"\n{'sıra':>4} {'komut':<22} {'enlem':>12} {'boylam':>12} {'irtifa':>7} {'p1':>5} {'p2':>5}  durum")
    hata = 0
    for g, o in zip(gonderilen, okunan):
        ad = C.enums['MAV_CMD'][o.command].name.replace('MAV_CMD_', '')
        ayni = (o.seq == 0) or (o.command == g['komut'] and abs(o.x - int(g['lat'] * 1e7)) <= 1
                                and abs(o.y - int(g['lon'] * 1e7)) <= 1 and abs(o.z - g['alt']) < 0.01
                                and o.param1 == g['p1'] and o.param2 == g['p2'])
        hata += 0 if ayni else 1
        print(f"{o.seq:>4} {ad:<22} {o.x / 1e7:12.7f} {o.y / 1e7:12.7f} {o.z:7.1f} {o.param1:5g} {o.param2:5g}  "
              f"{'home' if o.seq == 0 else ('OK' if ayni else 'FARKLI!')}")
    if len(okunan) != len(gonderilen) or hata:
        raise SystemExit(f"\nDOĞRULAMA BAŞARISIZ: {hata} farklı öğe, araçta {len(okunan)} öğe var")
    print(f"\n[DOĞRULAMA] {len(okunan)} öğenin hepsi araçta, gönderilenle aynı.")

    waypoints_dosyasi_yaz(args.dosya, okunan)
    print(f"[DOSYA] {args.dosya}  (QGC: Plan > File > Open)")


if __name__ == '__main__':
    main()
