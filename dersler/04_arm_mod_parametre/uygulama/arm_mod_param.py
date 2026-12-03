#!/usr/bin/env python3
"""
Ders 4 – Uygulama çözümü: hazır olmayı bekle, parametre oku/yaz, mod değiştir, arm/disarm.

Ne yapar?
  1. Bağlanır, GPS 3D fix + ön-uçuş (prearm) kontrolleri geçene kadar bekler.
  2. TKOFF_ALT parametresini okur, yeni değer yazar, geri okuyup doğrular.
  3. MANUAL moduna geçer, aracı ARM eder, 3 s bekler, DISARM eder.
  Her komutta aracın cevabını (COMMAND_ACK / HEARTBEAT) kontrol eder: "gönderdim" yetmez,
  "araç kabul etti" görülmeli.

Kullanım (simülasyon açıkken, depo kökünden):
  venv/bin/python dersler/04_arm_mod_parametre/uygulama/arm_mod_param.py [--tkoff-alt 40]
"""
import argparse
import time

from pymavlink import mavutil

C = mavutil.mavlink


def baglan(adres):
    m = mavutil.mavlink_connection(adres, source_system=250)
    print(f"[BAĞLANTI] {adres} bekleniyor...")
    if m.wait_heartbeat(timeout=30) is None:
        raise SystemExit("HEARTBEAT gelmedi. Simülasyon açık mı? (./sim.sh)")
    print(f"[BAĞLANTI] Araç: sistem={m.target_system}")
    # GPS ve SYS_STATUS'u saniyede 2 kez iste (hazırlık kontrolü bunlara bakıyor)
    for mesaj_id in (C.MAVLINK_MSG_ID_GPS_RAW_INT, C.MAVLINK_MSG_ID_SYS_STATUS):
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_SET_MESSAGE_INTERVAL, 0, mesaj_id, 500000, 0, 0, 0, 0, 0)
    return m


def ucusa_hazir_bekle(m, zaman_asimi=120):
    """GPS 3D fix + PREARM kontrolleri geçene kadar bekler."""
    print("[HAZIRLIK] GPS ve ön-uçuş kontrolleri bekleniyor (SITL açılışında ~30 s sürebilir)...")
    bitis = time.time() + zaman_asimi
    gps_ok = prearm_ok = False
    while time.time() < bitis:
        msg = m.recv_match(type=['GPS_RAW_INT', 'SYS_STATUS', 'STATUSTEXT'], blocking=True, timeout=2)
        if msg is None:
            continue
        if msg.get_type() == 'GPS_RAW_INT':
            gps_ok = msg.fix_type >= 3                 # 3 = 3D fix (SITL çoğu zaman 6 = RTK verir)
        elif msg.get_type() == 'SYS_STATUS':
            # SYS_STATUS'taki PREARM_CHECK biti: tüm arm kontrolleri geçti mi?
            prearm_ok = bool(msg.onboard_control_sensors_health & C.MAV_SYS_STATUS_PREARM_CHECK)
        elif msg.get_type() == 'STATUSTEXT' and 'PreArm' in msg.text:
            print(f"   {msg.text}")                    # neden hazır olmadığını araç söyler
        if gps_ok and prearm_ok:
            print("[HAZIRLIK] Araç hazır.")
            return
    raise SystemExit("Araç zamanında hazır olmadı")


def param_oku(m, ad):
    m.mav.param_request_read_send(m.target_system, m.target_component, ad.encode(), -1)
    msg = m.recv_match(type='PARAM_VALUE', blocking=True, timeout=5,
                       condition=f'PARAM_VALUE.param_id=="{ad}"')
    if msg is None:
        raise SystemExit(f"{ad} okunamadı")
    return msg.param_value


def param_yaz(m, ad, deger):
    # Araç yazdığı değeri PARAM_VALUE ile geri yollar: bu bizim "onay"ımız
    m.mav.param_set_send(m.target_system, m.target_component, ad.encode(), float(deger),
                         C.MAV_PARAM_TYPE_REAL32)
    msg = m.recv_match(type='PARAM_VALUE', blocking=True, timeout=5,
                       condition=f'PARAM_VALUE.param_id=="{ad}"')
    if msg is None or abs(msg.param_value - deger) > 1e-3:
        raise SystemExit(f"{ad} yazılamadı")
    return msg.param_value


def mod_ayarla(m, mod_adi, zaman_asimi=10):
    mod_no = m.mode_mapping()[mod_adi]          # "MANUAL" -> 0, "AUTO" -> 10 ... (ArduPlane)
    bitis = time.time() + zaman_asimi
    while time.time() < bitis:
        m.set_mode(mod_no)
        hb = m.recv_match(type='HEARTBEAT', blocking=True, timeout=2)
        # Modun gerçekten değiştiğini HEARTBEAT'ten doğrula
        if hb and hb.get_srcSystem() == m.target_system and hb.custom_mode == mod_no:
            print(f"[MOD] {mod_adi}")
            return
    raise SystemExit(f"{mod_adi} moduna geçilemedi")


def arm_disarm(m, arm, zaman_asimi=20):
    """arm=True -> ARM, arm=False -> DISARM. HEARTBEAT'teki ARMED bitiyle doğrular."""
    hedef = 'ARM' if arm else 'DISARM'
    bitis = time.time() + zaman_asimi
    while time.time() < bitis:
        m.mav.command_long_send(m.target_system, m.target_component,
                                C.MAV_CMD_COMPONENT_ARM_DISARM, 0,
                                1 if arm else 0, 0, 0, 0, 0, 0, 0)
        for _ in range(4):
            msg = m.recv_match(type=['COMMAND_ACK', 'HEARTBEAT', 'STATUSTEXT'], blocking=True, timeout=1)
            if msg is None:
                continue
            if msg.get_type() == 'STATUSTEXT':
                print(f"   {msg.text}")
            elif msg.get_type() == 'COMMAND_ACK' and msg.command == C.MAV_CMD_COMPONENT_ARM_DISARM \
                    and msg.result != C.MAV_RESULT_ACCEPTED:
                print(f"   {hedef} reddedildi (sonuç kodu {msg.result}), tekrar deneniyor")
            elif msg.get_type() == 'HEARTBEAT' and msg.get_srcSystem() == m.target_system:
                armed = bool(msg.base_mode & C.MAV_MODE_FLAG_SAFETY_ARMED)
                if armed == arm:
                    print(f"[{hedef}] tamam")
                    return
    raise SystemExit(f"{hedef} yapılamadı")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    ap.add_argument('--tkoff-alt', type=float, default=40, help='TKOFF_ALT için yazılacak değer (m)')
    args = ap.parse_args()

    m = baglan(args.baglanti)
    ucusa_hazir_bekle(m)

    eski = param_oku(m, 'TKOFF_ALT')
    print(f"[PARAM] TKOFF_ALT = {eski:.0f} m")
    yeni = param_yaz(m, 'TKOFF_ALT', args.tkoff_alt)
    print(f"[PARAM] TKOFF_ALT -> {yeni:.0f} m yazıldı ve doğrulandı")

    mod_ayarla(m, 'MANUAL')
    arm_disarm(m, True)
    print("   3 s arm'lı bekleniyor (Gazebo'da pervane dönmez: MANUAL'de gaz çubuğu sıfırda)")
    time.sleep(3)
    arm_disarm(m, False)

    param_yaz(m, 'TKOFF_ALT', eski)
    print(f"[PARAM] TKOFF_ALT eski değerine ({eski:.0f} m) geri alındı. Bitti.")


if __name__ == '__main__':
    main()
