#!/usr/bin/env python3
"""
Ders 3 – Uygulama çözümü: araca bağlan ve telemetriyi oku.

Ne yapar?
  1. MAVLink bağlantısını açar ve aracın HEARTBEAT (kalp atışı) mesajını bekler.
  2. Araçtan istediğimiz mesajları istediğimiz hızda göndermesini ister (SET_MESSAGE_INTERVAL).
  3. Gelen mesajlardan bir "durum" sözlüğü günceller, saniyede bir ekrana tek satır yazar.

Kullanım (simülasyon açıkken, depo kökünden):
  venv/bin/python dersler/03_pymavlink_telemetri/uygulama/telemetri_oku.py [--sure 30]
"""
import argparse
import math
import time

from pymavlink import mavutil

C = mavutil.mavlink   # sabitlere kısa erişim: C.MAV_MODE_FLAG_SAFETY_ARMED gibi


def baglan(adres):
    # udpin:127.0.0.1:14551 -> "bu porttan DİNLE". sim.sh MAVLink akışını buraya gönderiyor.
    # source_system=250: QGroundControl/MAVProxy 255 kullanır; karışmasın diye farklı kimlik.
    m = mavutil.mavlink_connection(adres, source_system=250)
    print(f"[BAĞLANTI] {adres} dinleniyor, HEARTBEAT bekleniyor...")
    hb = m.wait_heartbeat(timeout=30)
    if hb is None:
        raise SystemExit("HEARTBEAT gelmedi. Simülasyon açık mı? (./sim.sh)")
    print(f"[BAĞLANTI] Araç bulundu: sistem={m.target_system} bileşen={m.target_component}")
    print(f"           araç tipi={hb.type} (1=sabit kanat)  otopilot={hb.autopilot} (3=ArduPilot)")
    return m


def mesaj_hizi_ayarla(m, mesaj_id, hz):
    """Araçtan bir mesajı saniyede 'hz' kez göndermesini iste."""
    aralik_us = int(1e6 / hz)                       # MAVLink aralığı mikrosaniye ister
    m.mav.command_long_send(m.target_system, m.target_component,
                            C.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                            mesaj_id, aralik_us, 0, 0, 0, 0, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    ap.add_argument('--sure', type=float, default=20, help='kaç saniye okunsun')
    args = ap.parse_args()

    m = baglan(args.baglanti)

    # Hangi mesajı kaç Hz istiyoruz
    for mesaj_id, hz in [(C.MAVLINK_MSG_ID_ATTITUDE, 5),
                         (C.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, 2),
                         (C.MAVLINK_MSG_ID_VFR_HUD, 2),
                         (C.MAVLINK_MSG_ID_GPS_RAW_INT, 1),
                         (C.MAVLINK_MSG_ID_SYS_STATUS, 1)]:
        mesaj_hizi_ayarla(m, mesaj_id, hz)

    durum = dict(mod='?', armed=False, roll=0.0, pitch=0.0, yaw=0.0,
                 lat=0.0, lon=0.0, irtifa=0.0, hava_hizi=0.0, gaz=0,
                 gps_fix=0, uydu=0, batarya=0.0)
    sayac = {}                      # hangi mesajdan kaç tane geldi (merak edenler için)
    t0 = son_yazim = time.time()

    while time.time() - t0 < args.sure:
        msg = m.recv_match(blocking=True, timeout=1)
        if msg is None:
            continue
        tip = msg.get_type()
        sayac[tip] = sayac.get(tip, 0) + 1

        # Kalp atışı: QGC/MAVProxy de HEARTBEAT yollar; sadece ARACINKİNİ al
        if tip == 'HEARTBEAT' and msg.get_srcSystem() == m.target_system and msg.type != C.MAV_TYPE_GCS:
            durum['mod'] = mavutil.mode_string_v10(msg)              # sayı -> "MANUAL", "AUTO"...
            durum['armed'] = bool(msg.base_mode & C.MAV_MODE_FLAG_SAFETY_ARMED)
        elif tip == 'ATTITUDE':                                      # açılar radyan
            durum['roll'] = math.degrees(msg.roll)
            durum['pitch'] = math.degrees(msg.pitch)
            durum['yaw'] = math.degrees(msg.yaw)
        elif tip == 'GLOBAL_POSITION_INT':                           # tamsayı birimler!
            durum['lat'] = msg.lat / 1e7                             # 1e-7 derece -> derece
            durum['lon'] = msg.lon / 1e7
            durum['irtifa'] = msg.relative_alt / 1000                # mm -> m (home'a göre)
        elif tip == 'VFR_HUD':
            durum['hava_hizi'] = msg.airspeed
            durum['gaz'] = msg.throttle
        elif tip == 'GPS_RAW_INT':
            durum['gps_fix'] = msg.fix_type                          # 3 = 3D fix
            durum['uydu'] = msg.satellites_visible
        elif tip == 'SYS_STATUS':
            durum['batarya'] = msg.voltage_battery / 1000            # mV -> V
        elif tip == 'STATUSTEXT':
            print(f"   [ARAÇ DİYOR] {msg.text}")

        if time.time() - son_yazim >= 1.0:
            son_yazim = time.time()
            d = durum
            print(f"[{son_yazim - t0:5.1f}s] {d['mod']:<7} {'ARM' if d['armed'] else 'DIS'}  "
                  f"roll={d['roll']:6.1f}° pitch={d['pitch']:6.1f}° yön={d['yaw']:7.1f}°  "
                  f"konum=({d['lat']:.6f}, {d['lon']:.6f}) irt={d['irtifa']:5.1f}m  "
                  f"hava={d['hava_hizi']:4.1f}m/s gaz=%{d['gaz']}  "
                  f"GPS fix={d['gps_fix']} uydu={d['uydu']}  bat={d['batarya']:.1f}V")

    print("\nGelen mesaj sayıları:")
    for tip, n in sorted(sayac.items(), key=lambda x: -x[1])[:12]:
        print(f"  {tip:<24} {n}")


if __name__ == '__main__':
    main()
