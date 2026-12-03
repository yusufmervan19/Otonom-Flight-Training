#!/usr/bin/env python3
"""
Ders 7 – Final: tam otonom kalkış -> trafik paterni -> iniş, ve uçuş raporu.

Önceki derslerde yazdığın her şey burada birleşiyor:
  Ders 3: bağlantı ve telemetri      Ders 4: hazırlık, mod, arm
  Ders 5: kalkışı ölçmek             Ders 6: görev oluşturma ve yükleme
Yeni olan: görevin sonuna İNİŞ dizisi (DO_LAND_START + final + NAV_LAND) ve inişin
değerlendirilmesi (pistte mi durdu, ne kadar sert temas etti).

Görev (üstten bakış, pist kuzeye bakıyor, pist 1500 m, home pistin ortasında):

        WP3 (700, 350) <----------- WP2 (700, 0)
           |                           ^
           |  mansap (downwind)        |  tırmanış
           v                           |
        WP5 (-1100, 350)          [ PİST ]  <- kalkış (0, 0)
           |                           ^
           +------> WP6 (-1100, 0) ----+-> İNİŞ noktası (-300, 0), pist üzerinde kuzeye doğru
                    final başı (40 m)       süzülme eğimi 40 m / 800 m ≈ 2.9°

Kullanım (simülasyonu YENİ açmış olarak, depo kökünden):
  ./sim.sh
  venv/bin/python dersler/07_otonom_kalkis_inis/uygulama/kalkis_inis.py [--irtifa 50]
Çıkış kodu: 0 = kalkış ve iniş başarılı, 2 = başarısız (rapor neden olduğunu söyler)
"""
import argparse
import csv
import math
import os
import sys
import time
from datetime import datetime

from pymavlink import mavutil

C = mavutil.mavlink

# ---- Pist ve görev geometrisi (metre, pist eksenine göre: ileri, sağ) --------------------
PIST_YONU_DEG = 0.0
PIST_UZUNLUK_M = 1500.0
PIST_GENISLIK_M = 100.0
TIRMANIS_WP = (700, 0)
DONUS_WP = (700, 350, 60)
MANSAP_SONU_WP = (-1100, 350, 60)
FINAL_BASI_WP = (-1100, 0, 40)
INIS_NOKTASI = (-300, 0)
SERT_INIS_MS = 1.5            # yere son 3 m'de bundan hızlı alçalma -> "sert iniş"
DUNYA_YARICAPI_M = 6378137.0


def pistten_konuma(home_lat, home_lon, ileri_m, sag_m):
    yon = math.radians(PIST_YONU_DEG)
    kuzey = ileri_m * math.cos(yon) - sag_m * math.sin(yon)
    dogu = ileri_m * math.sin(yon) + sag_m * math.cos(yon)
    dlat = math.degrees(kuzey / DUNYA_YARICAPI_M)
    dlon = math.degrees(dogu / (DUNYA_YARICAPI_M * math.cos(math.radians(home_lat))))
    return home_lat + dlat, home_lon + dlon


def konumdan_piste(home_lat, home_lon, lat, lon):
    """pistten_konuma'nın tersi: enlem/boylam -> (ileri, sağ) metre."""
    kuzey = math.radians(lat - home_lat) * DUNYA_YARICAPI_M
    dogu = math.radians(lon - home_lon) * DUNYA_YARICAPI_M * math.cos(math.radians(home_lat))
    yon = math.radians(PIST_YONU_DEG)
    return (kuzey * math.cos(yon) + dogu * math.sin(yon),
            -kuzey * math.sin(yon) + dogu * math.cos(yon))


# ---- Bağlantı ve hazırlık (Ders 3-4) ---------------------------------------------------
def baglan(adres):
    m = mavutil.mavlink_connection(adres, source_system=250)
    print(f"[BAĞLANTI] {adres} bekleniyor...")
    if m.wait_heartbeat(timeout=30) is None:
        raise SystemExit("HEARTBEAT gelmedi. Simülasyon açık mı? (./sim.sh)")
    m.mav.request_data_stream_send(m.target_system, m.target_component, C.MAV_DATA_STREAM_ALL, 4, 1)
    # Temas anını kaçırmamak için konum ve HUD 10 Hz
    for mesaj_id in (C.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, C.MAVLINK_MSG_ID_VFR_HUD):
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_SET_MESSAGE_INTERVAL, 0, mesaj_id, 100000, 0, 0, 0, 0, 0)
    return m


def ucusa_hazir_bekle(m, zaman_asimi=120):
    print("[HAZIRLIK] GPS ve ön-uçuş kontrolleri bekleniyor...")
    bitis = time.time() + zaman_asimi
    gps_ok = prearm_ok = False
    while time.time() < bitis:
        msg = m.recv_match(type=['GPS_RAW_INT', 'SYS_STATUS', 'STATUSTEXT'], blocking=True, timeout=2)
        if msg is None:
            continue
        if msg.get_type() == 'GPS_RAW_INT':
            gps_ok = msg.fix_type >= 3
        elif msg.get_type() == 'SYS_STATUS':
            prearm_ok = bool(msg.onboard_control_sensors_health & C.MAV_SYS_STATUS_PREARM_CHECK)
        elif msg.get_type() == 'STATUSTEXT' and 'PreArm' in msg.text:
            print(f"   {msg.text}")
        if gps_ok and prearm_ok:
            print("[HAZIRLIK] Araç hazır.")
            return
    raise SystemExit("Araç zamanında hazır olmadı")


def home_al(m):
    for _ in range(10):
        m.mav.command_long_send(m.target_system, m.target_component, C.MAV_CMD_REQUEST_MESSAGE, 0,
                                C.MAVLINK_MSG_ID_HOME_POSITION, 0, 0, 0, 0, 0, 0)
        msg = m.recv_match(type='HOME_POSITION', blocking=True, timeout=2)
        if msg:
            return msg.latitude / 1e7, msg.longitude / 1e7
    raise SystemExit("Home alınamadı")


def mod_ayarla(m, mod_adi, zaman_asimi=10):
    mod_no = m.mode_mapping()[mod_adi]
    bitis = time.time() + zaman_asimi
    while time.time() < bitis:
        m.set_mode(mod_no)
        hb = m.recv_match(type='HEARTBEAT', blocking=True, timeout=2)
        if hb and hb.get_srcSystem() == m.target_system and hb.custom_mode == mod_no:
            print(f"[MOD] {mod_adi}")
            return
    raise SystemExit(f"{mod_adi} moduna geçilemedi")


def arm_et(m, zaman_asimi=20):
    bitis = time.time() + zaman_asimi
    while time.time() < bitis:
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
        for _ in range(4):
            msg = m.recv_match(type=['HEARTBEAT', 'STATUSTEXT'], blocking=True, timeout=1)
            if msg and msg.get_type() == 'STATUSTEXT':
                print(f"   {msg.text}")
            elif msg and msg.get_srcSystem() == m.target_system \
                    and msg.base_mode & C.MAV_MODE_FLAG_SAFETY_ARMED:
                print("[ARM] tamam")
                return
    raise SystemExit("ARM yapılamadı")


# ---- Görev (Ders 6 + iniş dizisi) -------------------------------------------------------
def gorev_olustur(home_lat, home_lon, irtifa):
    REL = C.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT

    def oge(komut, ileri, sag, alt, p1=0.0):
        lat, lon = pistten_konuma(home_lat, home_lon, ileri, sag)
        return dict(komut=komut, frame=REL, lat=lat, lon=lon, alt=float(alt), p1=float(p1))

    return [
        oge(C.MAV_CMD_NAV_WAYPOINT, 0, 0, 0),                     # 0: home
        oge(C.MAV_CMD_NAV_TAKEOFF, 0, 0, irtifa, p1=12),          # 1: kalkış
        oge(C.MAV_CMD_NAV_WAYPOINT, *TIRMANIS_WP, irtifa),        # 2: tırmanış
        oge(C.MAV_CMD_NAV_WAYPOINT, *DONUS_WP),                   # 3: sağa dönüş
        # 4: İniş dizisinin BAŞLANGIÇ İŞARETİ. Kendisi bir yere gitmez. RTL olursa
        #    (RTL_AUTOLAND=2) uçak doğrudan buraya atlar ve inişi buradan yapar.
        oge(C.MAV_CMD_DO_LAND_START, DONUS_WP[0], DONUS_WP[1], 0),
        oge(C.MAV_CMD_NAV_WAYPOINT, *MANSAP_SONU_WP),             # 5: mansap sonu
        # 6: Final başı. İniş eğimi BU noktadan iniş noktasına çizilir.
        oge(C.MAV_CMD_NAV_WAYPOINT, *FINAL_BASI_WP),
        # 7: İniş. irtifa 0 = home seviyesi. Uçak bu noktaya süzülür, flare yapar, teker koyar.
        oge(C.MAV_CMD_NAV_LAND, *INIS_NOKTASI, 0),
    ]


def gorev_yukle(m, ogeler):
    m.mav.mission_count_send(m.target_system, m.target_component, len(ogeler), C.MAV_MISSION_TYPE_MISSION)
    while True:
        msg = m.recv_match(type=['MISSION_REQUEST_INT', 'MISSION_REQUEST', 'MISSION_ACK'],
                           blocking=True, timeout=5)
        if msg is None:
            raise SystemExit("Görev yükleme zaman aşımı")
        if msg.get_type() == 'MISSION_ACK':
            if msg.type != C.MAV_MISSION_ACCEPTED:
                raise SystemExit(f"Görev reddedildi, hata kodu {msg.type}")
            break
        o = ogeler[msg.seq]
        m.mav.mission_item_int_send(m.target_system, m.target_component, msg.seq, o['frame'], o['komut'],
                                    0, 1, o['p1'], 0, 0, 0,
                                    int(o['lat'] * 1e7), int(o['lon'] * 1e7), o['alt'],
                                    C.MAV_MISSION_TYPE_MISSION)
    # Kısa doğrulama: araçtaki öğe sayısı
    m.mav.mission_request_list_send(m.target_system, m.target_component, C.MAV_MISSION_TYPE_MISSION)
    cevap = m.recv_match(type='MISSION_COUNT', blocking=True, timeout=5)
    if cevap is None or cevap.count != len(ogeler):
        raise SystemExit("Görev doğrulanamadı")
    m.mav.mission_ack_send(m.target_system, m.target_component, C.MAV_MISSION_ACCEPTED,
                           C.MAV_MISSION_TYPE_MISSION)
    # Görev 1. öğeden (kalkış) başlasın
    m.mav.mission_set_current_send(m.target_system, m.target_component, 1)
    print(f"[GÖREV] {len(ogeler)} öğe yüklendi ve doğrulandı")


# ---- Uçuşu izleme ----------------------------------------------------------------------
def ucusu_izle(m, home, irtifa, inis_sira, csv_yolu, zaman_asimi=900):
    home_lat, home_lon = home
    d = dict(mod='?', armed=True, lat=home_lat, lon=home_lon, irtifa=0.0,
             hava=0.0, yer=0.0, gaz=0, dikey=0.0, wp=0)
    o = dict(max_irtifa=0.0, kalkis_ok=False, kalkis_s=None, inis_basladi=False,
             temas_s=None, disarm=False, max_alcalma=0.0)
    t0 = time.time()
    son = -1.0
    with open(csv_yolu, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s', 'mod', 'armed', 'irtifa_m', 'hava_hizi', 'yer_hizi', 'gaz', 'dikey_hiz',
                    'wp', 'pist_ileri_m', 'pist_sag_m'])
        while time.time() - t0 < zaman_asimi:
            msg = m.recv_match(blocking=True, timeout=1)
            if msg is not None:
                tip = msg.get_type()
                if tip == 'HEARTBEAT' and msg.get_srcSystem() == m.target_system and msg.type != C.MAV_TYPE_GCS:
                    d['mod'] = mavutil.mode_string_v10(msg)
                    d['armed'] = bool(msg.base_mode & C.MAV_MODE_FLAG_SAFETY_ARMED)
                elif tip == 'GLOBAL_POSITION_INT':
                    d['lat'], d['lon'] = msg.lat / 1e7, msg.lon / 1e7
                    d['irtifa'] = msg.relative_alt / 1000
                elif tip == 'VFR_HUD':
                    d.update(hava=msg.airspeed, yer=msg.groundspeed, gaz=msg.throttle, dikey=msg.climb)
                elif tip == 'MISSION_CURRENT':
                    d['wp'] = msg.seq
                elif tip == 'STATUSTEXT':
                    print(f"   >> {msg.text}")

            t = time.time() - t0
            o['max_irtifa'] = max(o['max_irtifa'], d['irtifa'])
            if not o['kalkis_ok'] and d['irtifa'] >= 0.9 * irtifa:
                o['kalkis_ok'], o['kalkis_s'] = True, t
                print(f"[OLAY] Kalkış tamam: {d['irtifa']:.1f} m, {t:.0f} s")
            if not o['inis_basladi'] and d['wp'] == inis_sira:
                o['inis_basladi'] = True
                print("[OLAY] İniş yaklaşması başladı (NAV_LAND aktif)")
            # Yere son 3 m: en büyük alçalma hızını kaydet (climb negatifse alçalıyor)
            if o['inis_basladi'] and o['temas_s'] is None and d['irtifa'] < 3.0:
                o['max_alcalma'] = max(o['max_alcalma'], -d['dikey'])
            if o['inis_basladi'] and o['temas_s'] is None and d['irtifa'] < 0.5:
                o['temas_s'] = t
                print(f"[OLAY] Yere temas (~{t:.0f} s)")
            if o['kalkis_ok'] and not d['armed']:
                o['disarm'] = True
                print("[OLAY] Araç disarm oldu – uçuş bitti")

            if t - son >= 1.0 or o['disarm']:
                son = t
                ileri, sag = konumdan_piste(home_lat, home_lon, d['lat'], d['lon'])
                print(f"[{t:6.1f}s] {d['mod']:<6} {'ARM' if d['armed'] else 'DIS'} irt={d['irtifa']:6.1f}m "
                      f"hava={d['hava']:4.1f} yer={d['yer']:4.1f}m/s gaz=%{d['gaz']:<3} WP={d['wp']} "
                      f"pist(ileri={ileri:7.1f}, sağ={sag:6.1f})")
                w.writerow([f"{t:.1f}", d['mod'], int(d['armed']), f"{d['irtifa']:.2f}", f"{d['hava']:.2f}",
                            f"{d['yer']:.2f}", d['gaz'], f"{d['dikey']:.2f}", d['wp'], f"{ileri:.1f}", f"{sag:.1f}"])
                f.flush()
            if o['disarm']:
                break
    o['son_konum'] = konumdan_piste(home_lat, home_lon, d['lat'], d['lon'])
    o['son_irtifa'] = d['irtifa']
    o['sure'] = time.time() - t0
    return o


def rapor(o, irtifa):
    ileri, sag = o['son_konum']
    pist_icinde = abs(ileri) <= PIST_UZUNLUK_M / 2 and abs(sag) <= PIST_GENISLIK_M / 2
    yumusak = o['max_alcalma'] <= SERT_INIS_MS
    inis_ok = o['disarm'] and o['inis_basladi'] and pist_icinde and o['son_irtifa'] < 2 and yumusak
    print("\n================ UÇUŞ RAPORU ================")
    print(f"Kalkış : {'BAŞARILI' if o['kalkis_ok'] else 'BAŞARISIZ'}  (hedef {irtifa:.0f} m, "
          f"en yüksek {o['max_irtifa']:.1f} m" + (f", {o['kalkis_s']:.0f} s'de)" if o['kalkis_s'] else ")"))
    print(f"İniş   : {'BAŞARILI' if inis_ok else 'BAŞARISIZ'}  (pist içinde={pist_icinde}, "
          f"son 3 m'de en büyük alçalma {o['max_alcalma']:.2f} m/s, sınır {SERT_INIS_MS} m/s"
          f"{'' if yumusak else ' -> SERT İNİŞ'})")
    print(f"Duruş  : pist ekseninde {ileri:+.1f} m ileri, {sag:+.1f} m sağ "
          f"(iniş noktasından {ileri - INIS_NOKTASI[0]:+.1f} m ileride)")
    print(f"Süre   : {o['sure']:.0f} s")
    print("=============================================")
    return o['kalkis_ok'] and inis_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    ap.add_argument('--irtifa', type=float, default=50.0)
    kok = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
    ap.add_argument('--log-dizini', default=os.path.join(kok, 'loglar'))
    args = ap.parse_args()

    os.makedirs(args.log_dizini, exist_ok=True)
    csv_yolu = os.path.join(args.log_dizini, datetime.now().strftime('ucus_%Y%m%d_%H%M%S.csv'))

    m = baglan(args.baglanti)
    ucusa_hazir_bekle(m)
    home = home_al(m)
    print(f"[HOME] {home[0]:.7f}, {home[1]:.7f}")

    ogeler = gorev_olustur(*home, args.irtifa)
    gorev_yukle(m, ogeler)
    inis_sira = next(i for i, g in enumerate(ogeler) if g['komut'] == C.MAV_CMD_NAV_LAND)

    # Arm'dan önce MANUAL (arm anında beklenmedik gaz olmasın), sonra AUTO -> NAV_TAKEOFF başlar
    mod_ayarla(m, 'MANUAL')
    arm_et(m)
    mod_ayarla(m, 'AUTO')

    try:
        o = ucusu_izle(m, home, args.irtifa, inis_sira, csv_yolu)
    except KeyboardInterrupt:
        print("\n[İPTAL] Betik durdu ama uçak AUTO'da uçmaya devam ediyor. QGC'den RTL verebilirsin.")
        sys.exit(1)

    basarili = rapor(o, args.irtifa)
    print(f"Telemetri CSV: {csv_yolu}")
    sys.exit(0 if basarili else 2)


if __name__ == '__main__':
    main()
