#!/usr/bin/env python3
"""
Ders 5 – Uygulama çözümü: TAKEOFF moduyla otonom kalkış ve kalkışı ölçme.

Ne yapar?
  1. Hazır olmayı bekler, TKOFF_ALT'ı (kalkış irtifası) ayarlar.
  2. TAKEOFF moduna geçer ve ARM eder -> ArduPlane gazı açar, pistte hızlanır, kalkar,
     TKOFF_ALT'a tırmanır ve kalkış yönünde TKOFF_DIST kadar ileride tur atmaya (loiter) başlar.
  3. Kalkışı saniye saniye ölçer: hız, irtifa, pitch, gaz. Kalkış raporu verir.
  4. Sonunda RTL (eve dön) verir. Uçak home üzerinde tur atar; İNİŞ YOK (iniş Ders 7'de).
     Bitirmek için: ./sim.sh stop

Kullanım (simülasyonu YENİ açmış olarak, depo kökünden):
  ./sim.sh
  venv/bin/python dersler/05_ilk_kalkis/uygulama/takeoff_modu.py [--irtifa 40]
"""
import argparse
import math
import time

from pymavlink import mavutil

C = mavutil.mavlink


# ---- Ders 4'teki yardımcı fonksiyonlar (aynen) ----------------------------------------
def baglan(adres):
    m = mavutil.mavlink_connection(adres, source_system=250)
    print(f"[BAĞLANTI] {adres} bekleniyor...")
    if m.wait_heartbeat(timeout=30) is None:
        raise SystemExit("HEARTBEAT gelmedi. Simülasyon açık mı? (./sim.sh)")
    # Uçuşu izlemek için gereken mesajları 4 Hz iste
    for mesaj_id in (C.MAVLINK_MSG_ID_GPS_RAW_INT, C.MAVLINK_MSG_ID_SYS_STATUS,
                     C.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, C.MAVLINK_MSG_ID_VFR_HUD,
                     C.MAVLINK_MSG_ID_ATTITUDE):
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_SET_MESSAGE_INTERVAL, 0, mesaj_id, 250000, 0, 0, 0, 0, 0)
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


def param_yaz(m, ad, deger):
    m.mav.param_set_send(m.target_system, m.target_component, ad.encode(), float(deger),
                         C.MAV_PARAM_TYPE_REAL32)
    msg = m.recv_match(type='PARAM_VALUE', blocking=True, timeout=5,
                       condition=f'PARAM_VALUE.param_id=="{ad}"')
    if msg is None or abs(msg.param_value - deger) > 1e-3:
        raise SystemExit(f"{ad} yazılamadı")
    print(f"[PARAM] {ad} = {deger:g}")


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


# ---- Bu dersin yenileri -----------------------------------------------------------------
def mesafe_m(lat1, lon1, lat2, lon2):
    """İki GPS noktası arası yatay mesafe (m). Birkaç km için düz-dünya yaklaşımı yeterli."""
    R = 6378137.0
    kuzey = math.radians(lat2 - lat1) * R
    dogu = math.radians(lon2 - lon1) * R * math.cos(math.radians(lat1))
    return math.hypot(kuzey, dogu)


def kalkisi_izle(m, hedef_irtifa, zaman_asimi=90):
    """Hedef irtifaya ulaşana kadar telemetriyi yazar, ölçümleri döndürür."""
    d = dict(mod='?', irtifa=0.0, hiz=0.0, gaz=0, pitch=0.0, lat=None, lon=None)
    olc = dict(yerden_kesme_s=None, yerden_kesme_hiz=None, max_pitch=0.0, varis_s=None)
    home = None
    t0 = son = time.time()
    while time.time() - t0 < zaman_asimi:
        msg = m.recv_match(blocking=True, timeout=1)
        if msg is not None:
            tip = msg.get_type()
            if tip == 'HEARTBEAT' and msg.get_srcSystem() == m.target_system and msg.type != C.MAV_TYPE_GCS:
                d['mod'] = mavutil.mode_string_v10(msg)
            elif tip == 'GLOBAL_POSITION_INT':
                d['irtifa'] = msg.relative_alt / 1000
                d['lat'], d['lon'] = msg.lat / 1e7, msg.lon / 1e7
                if home is None:
                    home = (d['lat'], d['lon'])          # kalkış anındaki konum = başlangıç
            elif tip == 'VFR_HUD':
                d['hiz'], d['gaz'] = msg.groundspeed, msg.throttle
            elif tip == 'ATTITUDE':
                d['pitch'] = math.degrees(msg.pitch)
            elif tip == 'STATUSTEXT':
                print(f"   >> {msg.text}")

        t = time.time() - t0
        olc['max_pitch'] = max(olc['max_pitch'], d['pitch'])
        # "Yerden kesme": irtifa 1 m'yi ilk geçtiği an
        if olc['yerden_kesme_s'] is None and d['irtifa'] > 1.0:
            olc['yerden_kesme_s'], olc['yerden_kesme_hiz'] = t, d['hiz']
            print(f"[OLAY] Yerden kesti: {t:.1f} s, yer hızı {d['hiz']:.1f} m/s")
        if d['irtifa'] >= 0.95 * hedef_irtifa:
            olc['varis_s'] = t
            print(f"[OLAY] Hedef irtifaya ulaştı: {d['irtifa']:.1f} m, {t:.1f} s")
            olc['mesafe'] = mesafe_m(*home, d['lat'], d['lon']) if home else 0
            return olc
        if t - son >= 1.0:
            son = t
            print(f"[{t:5.1f}s] {d['mod']:<8} irt={d['irtifa']:5.1f}m  yer hızı={d['hiz']:4.1f}m/s  "
                  f"pitch={d['pitch']:5.1f}°  gaz=%{d['gaz']}")
    raise SystemExit("Kalkış zaman aşımı: hedef irtifaya ulaşılamadı")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    ap.add_argument('--irtifa', type=float, default=40, help='kalkış irtifası, TKOFF_ALT (m)')
    args = ap.parse_args()

    m = baglan(args.baglanti)
    ucusa_hazir_bekle(m)
    param_yaz(m, 'TKOFF_ALT', args.irtifa)

    # Sıra önemli: önce TAKEOFF modu, sonra ARM. ARM anında gaz açılır, kalkış başlar.
    mod_ayarla(m, 'TAKEOFF')
    arm_et(m)
    olc = kalkisi_izle(m, args.irtifa)

    print("\n=========== KALKIŞ RAPORU ===========")
    print(f"Yerden kesme      : {olc['yerden_kesme_s']:.1f} s'de, {olc['yerden_kesme_hiz']:.1f} m/s yer hızıyla")
    print(f"Hedef irtifa      : {args.irtifa:.0f} m'ye {olc['varis_s']:.1f} s'de ulaşıldı")
    print(f"En büyük pitch    : {olc['max_pitch']:.1f}°  (tırmanışta burun yukarı)")
    print(f"Kalkış mesafesi   : başlangıçtan {olc['mesafe']:.0f} m")
    print("=====================================")

    # Uçak artık kendi kendine tur atıyor. Eve döndür (RTL): home üzerinde tur atar.
    time.sleep(5)
    mod_ayarla(m, 'RTL')
    print("Uçak home üzerinde tur atacak. İniş Ders 7'de. Kapatmak için: ./sim.sh stop")


if __name__ == '__main__':
    main()
