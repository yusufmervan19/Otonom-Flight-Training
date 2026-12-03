#!/usr/bin/env python3
"""
Ders 8 – ders kodu: düğmelerle ARM / KALKIŞ / İNİŞ yaptıran basit yer kontrol arayüzü.

Yapı (iki parça):
  Arac   : arka planda (ayrı iş parçacığında) uçakla MAVLink üzerinden konuşur.
           Mesajları okuyup 'durum' sözlüğünü günceller, düğmelerden gelen komutları sırayla uygular.
  Arayuz : tkinter penceresi. Saniyede birkaç kez 'durum'u ekrana yazar, düğmelere basılınca
           Arac'ın komut kuyruğuna iş bırakır. Pencere hiçbir zaman MAVLink beklerken donmaz.

Kullanım (simülasyon açıkken, depo kökünden):
  ./sim.sh
  venv/bin/python dersler/08_arayuz_kalkis_inis/uygulama/arayuz.py
"""
import argparse
import math
import queue
import threading
import time

from pymavlink import mavutil

C = mavutil.mavlink

# ---- Pist ve iniş geometrisi (Ders 7 ile aynı) -----------------------------------------
PIST_YONU_DEG = 0.0                  # pist kuzeye bakıyor
KALKIS_IRTIFA = 40                   # TAKEOFF modunun hedef yüksekliği (m)
# İniş dizisi: pist eksenine göre (ileri, sağ) metre ve irtifa
MANSAP_BASI = (700, 350, 60)         # pistin sağında, kalkış yönünün ilerisi
MANSAP_SONU = (-1100, 350, 60)       # pistin sağında, pistin gerisi
FINAL_BASI = (-1100, 0, 40)          # pist ekseninde, pistin 1100 m gerisi
INIS_NOKTASI = (-300, 0)             # pistin üzerinde
R = 6378137.0


def pistten_konuma(home_lat, home_lon, ileri, sag):
    yon = math.radians(PIST_YONU_DEG)
    kuzey = ileri * math.cos(yon) - sag * math.sin(yon)
    dogu = ileri * math.sin(yon) + sag * math.cos(yon)
    return (home_lat + math.degrees(kuzey / R),
            home_lon + math.degrees(dogu / (R * math.cos(math.radians(home_lat)))))


# =========================================================================================
# Arac: uçakla konuşan arka plan parçası
# =========================================================================================
class Arac:
    def __init__(self, adres):
        self.adres = adres
        self.m = None
        self.durum = dict(bagli=False, mod='-', armed=False, hazir=False, gps_fix=0, uydu=0,
                          irtifa=0.0, hava=0.0, yer=0.0, gaz=0, wp=0, prearm_ok=False)
        self.kayit = queue.Queue()      # arayüze gidecek yazılar (olay günlüğü)
        self.komutlar = queue.Queue()   # arayüzden gelen işler: 'arm', 'kalkis', 'inis'
        self.mesgul = False             # bir komut uygulanırken True (düğmeler kilitlenir)
        self.inis_sira = None           # yüklenen görevde NAV_LAND'in sıra numarası

    def log(self, metin):
        self.kayit.put(f"{time.strftime('%H:%M:%S')}  {metin}")

    # ---- Mesajları işle: her gelen mesajla 'durum'u güncelle (Ders 3'teki kalıp) ---------
    def isle(self, msg):
        d, tip = self.durum, msg.get_type()
        if tip == 'HEARTBEAT' and msg.get_srcSystem() == self.m.target_system and msg.type != C.MAV_TYPE_GCS:
            d['mod'] = mavutil.mode_string_v10(msg)
            d['armed'] = bool(msg.base_mode & C.MAV_MODE_FLAG_SAFETY_ARMED)
        elif tip == 'GLOBAL_POSITION_INT':
            d['irtifa'] = msg.relative_alt / 1000
        elif tip == 'VFR_HUD':
            d['hava'], d['yer'], d['gaz'] = msg.airspeed, msg.groundspeed, msg.throttle
        elif tip == 'GPS_RAW_INT':
            d['gps_fix'], d['uydu'] = msg.fix_type, msg.satellites_visible
        elif tip == 'SYS_STATUS':
            d['prearm_ok'] = bool(msg.onboard_control_sensors_health & C.MAV_SYS_STATUS_PREARM_CHECK)
        elif tip == 'MISSION_CURRENT':
            d['wp'] = msg.seq
        elif tip == 'STATUSTEXT':
            self.log(f"[UÇAK] {msg.text}")
        d['hazir'] = d['gps_fix'] >= 3 and d['prearm_ok']

    def oku(self, sure):
        """'sure' saniye boyunca gelen mesajları işle."""
        bitis = time.time() + sure
        while time.time() < bitis:
            msg = self.m.recv_match(blocking=True, timeout=0.1)
            if msg is not None:
                self.isle(msg)

    def bekle(self, kosul, sure):
        """Mesajları işlerken 'kosul()' doğru olana kadar bekle. Olduysa True."""
        bitis = time.time() + sure
        while time.time() < bitis:
            if kosul():
                return True
            self.oku(0.1)
        return kosul()

    # ---- Komut yardımcıları: gönder -> doğrula -> gerekirse tekrar (Ders 4'teki kural) ----
    def mod_ayarla(self, mod_adi):
        mod_no = self.m.mode_mapping()[mod_adi]
        for _ in range(5):
            self.m.set_mode(mod_no)
            if self.bekle(lambda: self.durum['mod'] == mod_adi, 2):
                return True
        self.log(f"HATA: {mod_adi} moduna geçilemedi")
        return False

    def param_yaz(self, ad, deger):
        self.m.mav.param_set_send(self.m.target_system, self.m.target_component, ad.encode(),
                                  float(deger), C.MAV_PARAM_TYPE_REAL32)
        msg = self.m.recv_match(type='PARAM_VALUE', blocking=True, timeout=3,
                                condition=f'PARAM_VALUE.param_id=="{ad}"')
        return msg is not None and abs(msg.param_value - deger) < 1e-3

    def home_al(self):
        for _ in range(5):
            self.m.mav.command_long_send(self.m.target_system, self.m.target_component,
                                         C.MAV_CMD_REQUEST_MESSAGE, 0,
                                         C.MAVLINK_MSG_ID_HOME_POSITION, 0, 0, 0, 0, 0, 0)
            msg = self.m.recv_match(type='HOME_POSITION', blocking=True, timeout=2)
            if msg:
                return msg.latitude / 1e7, msg.longitude / 1e7
        return None

    def gorev_yukle(self, ogeler):
        """Ders 6'daki görev protokolü: araç ister, biz göndeririz."""
        self.m.mav.mission_count_send(self.m.target_system, self.m.target_component, len(ogeler),
                                      C.MAV_MISSION_TYPE_MISSION)
        while True:
            msg = self.m.recv_match(type=['MISSION_REQUEST_INT', 'MISSION_REQUEST', 'MISSION_ACK'],
                                    blocking=True, timeout=5)
            if msg is None:
                return False
            if msg.get_type() == 'MISSION_ACK':
                return msg.type == C.MAV_MISSION_ACCEPTED
            komut, lat, lon, alt = ogeler[msg.seq]
            self.m.mav.mission_item_int_send(
                self.m.target_system, self.m.target_component, msg.seq,
                C.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT, komut, 0, 1, 0, 0, 0, 0,
                int(lat * 1e7), int(lon * 1e7), alt, C.MAV_MISSION_TYPE_MISSION)

    # ---- Düğmelerin yaptığı işler --------------------------------------------------------
    def arm(self):
        """ARM: önce MANUAL (arm anında motor kendiliğinden açılmasın), sonra arm et."""
        if not self.durum['hazir']:
            self.log("ARM reddedildi: uçak hazır değil (GPS / PreArm bekleniyor)")
            return
        if not self.mod_ayarla('MANUAL'):
            return
        for _ in range(5):
            self.m.mav.command_long_send(self.m.target_system, self.m.target_component,
                                         C.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
            if self.bekle(lambda: self.durum['armed'], 3):
                self.log("ARM tamam. Motor izinli ama MANUAL modda gaz yok, uçak bekliyor.")
                return
        self.log("HATA: arm edilemedi")

    def kalkis(self):
        """KALKIŞ: hedef yüksekliği yaz, TAKEOFF moduna geç. Gerisini ArduPilot yapar."""
        if not self.durum['armed']:
            self.log("KALKIŞ reddedildi: önce ARM")
            return
        if not self.param_yaz('TKOFF_ALT', KALKIS_IRTIFA):
            self.log("HATA: TKOFF_ALT yazılamadı")
            return
        if self.mod_ayarla('TAKEOFF'):
            self.log(f"KALKIŞ başladı: hedef {KALKIS_IRTIFA} m. Uçak oraya çıkıp daire çizecek.")

    def inis(self):
        """İNİŞ: iniş görevini hesapla, yükle, görevi iniş başlangıcından AUTO ile başlat."""
        if not self.durum['armed'] or self.durum['irtifa'] < 15:
            self.log("İNİŞ reddedildi: uçak havada değil")
            return
        # 1) Pist nerede? Ev (home) = kalkış noktası = pistin ortası
        home = self.home_al()
        if home is None:
            self.log("HATA: ev konumu alınamadı")
            return
        # 2) İniş dizisini piste göre hesapla
        p = lambda ileri, sag: pistten_konuma(home[0], home[1], ileri, sag)
        ogeler = [
            (C.MAV_CMD_NAV_WAYPOINT, *home, 0),                    # 0: ev
            (C.MAV_CMD_DO_LAND_START, 0, 0, 0),                    # 1: "iniş buradan başlar"
            (C.MAV_CMD_NAV_WAYPOINT, *p(*MANSAP_BASI[:2]), MANSAP_BASI[2]),   # 2: pistin yanına geç
            (C.MAV_CMD_NAV_WAYPOINT, *p(*MANSAP_SONU[:2]), MANSAP_SONU[2]),   # 3: pistin yanından geriye
            (C.MAV_CMD_NAV_WAYPOINT, *p(*FINAL_BASI[:2]), FINAL_BASI[2]),     # 4: pist eksenine dön
            (C.MAV_CMD_NAV_LAND, *p(*INIS_NOKTASI), 0),            # 5: süzül ve in
        ]
        self.inis_sira = 5
        # 3) Yükle
        if not self.gorev_yukle(ogeler):
            self.log("HATA: iniş görevi yüklenemedi")
            return
        self.log("İniş görevi yüklendi: pistin yanı → geri → final → iniş")
        # 4) Görevi 1. öğeden (DO_LAND_START) başlat ve AUTO'ya geç
        self.m.mav.mission_set_current_send(self.m.target_system, self.m.target_component, 1)
        self.oku(0.5)
        if self.mod_ayarla('AUTO'):
            self.log("İNİŞ başladı (AUTO). Uçak pist trafiğine giriyor.")

    # ---- Ana döngü (arka plan iş parçacığı) ------------------------------------------------
    def calis(self):
        self.log(f"Bağlanılıyor: {self.adres}")
        self.m = mavutil.mavlink_connection(self.adres, source_system=250)
        while self.m.wait_heartbeat(timeout=5) is None:
            self.log("HEARTBEAT yok. Simülasyon açık mı? (./sim.sh)")
        self.durum['bagli'] = True
        self.log(f"Bağlandı: sistem {self.m.target_system}")
        for mesaj_id, hz in [(C.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, 4), (C.MAVLINK_MSG_ID_VFR_HUD, 4),
                             (C.MAVLINK_MSG_ID_GPS_RAW_INT, 2), (C.MAVLINK_MSG_ID_SYS_STATUS, 2),
                             (C.MAVLINK_MSG_ID_MISSION_CURRENT, 2)]:
            self.m.mav.command_long_send(self.m.target_system, self.m.target_component,
                                         C.MAV_CMD_SET_MESSAGE_INTERVAL, 0, mesaj_id, int(1e6 / hz),
                                         0, 0, 0, 0, 0)
        onceki_armed = False
        while True:
            try:
                is_ = self.komutlar.get_nowait()
            except queue.Empty:
                is_ = None
            if is_:
                self.mesgul = True
                getattr(self, is_)()           # 'arm' -> self.arm() ...
                self.mesgul = False
            self.oku(0.1)
            # İniş bitti mi? (uçak kendini disarm eder)
            if onceki_armed and not self.durum['armed']:
                self.log("Uçak DISARM oldu" + (" – iniş tamamlandı." if self.durum['irtifa'] < 2 else "."))
            onceki_armed = self.durum['armed']


# =========================================================================================
# Arayuz: tkinter penceresi
# =========================================================================================
def arayuz_baslat(arac):
    import tkinter as tk
    from tkinter import ttk

    kok = tk.Tk()
    kok.title("Otonom Uçuş – Yer Kontrol")
    kok.geometry("620x560")

    # Durum paneli
    panel = ttk.LabelFrame(kok, text="Uçağın durumu", padding=10)
    panel.pack(fill='x', padx=10, pady=8)
    alanlar = [('bagli', 'Bağlantı'), ('hazir', 'Uçuşa hazır'), ('mod', 'Mod'), ('armed', 'Arm'),
               ('evre', 'Evre'), ('irtifa', 'İrtifa'), ('hava', 'Hava hızı'), ('gaz', 'Gaz'),
               ('gps', 'GPS')]
    degerler = {}
    for i, (anahtar, ad) in enumerate(alanlar):
        ttk.Label(panel, text=ad + ":", width=12).grid(row=i // 3, column=(i % 3) * 2, sticky='w', pady=2)
        etiket = ttk.Label(panel, text="-", width=14, font=('TkDefaultFont', 12, 'bold'))
        etiket.grid(row=i // 3, column=(i % 3) * 2 + 1, sticky='w')
        degerler[anahtar] = etiket

    # Düğmeler
    dugme_cercevesi = ttk.Frame(kok, padding=6)
    dugme_cercevesi.pack(fill='x', padx=10)
    dugmeler = {}
    for anahtar, yazi in [('arm', 'ARM'), ('kalkis', 'KALKIŞ'), ('inis', 'İNİŞ')]:
        b = tk.Button(dugme_cercevesi, text=yazi, font=('TkDefaultFont', 16, 'bold'), height=2,
                      command=lambda k=anahtar: arac.komutlar.put(k))
        b.pack(side='left', expand=True, fill='x', padx=6)
        dugmeler[anahtar] = b

    # Olay günlüğü
    ttk.Label(kok, text="Olaylar:").pack(anchor='w', padx=12)
    gunluk = tk.Text(kok, height=14, font=('Menlo', 11))
    gunluk.pack(fill='both', expand=True, padx=10, pady=(0, 10))

    def evre(d):
        """Uçağın hangi aşamada olduğunu insan diliyle söyle."""
        if not d['armed']:
            return 'yerde'
        if d['mod'] == 'MANUAL':
            return 'kalkışa hazır'
        if d['mod'] == 'TAKEOFF':
            return 'kalkış' if d['irtifa'] < KALKIS_IRTIFA * 0.95 else 'tur atıyor'
        if d['mod'] == 'AUTO' and arac.inis_sira is not None:
            return 'final / iniş' if d['wp'] >= arac.inis_sira else 'iniş yaklaşması'
        return d['mod'].lower()

    def guncelle():
        d = arac.durum
        degerler['bagli'].config(text='evet' if d['bagli'] else 'bekleniyor')
        degerler['hazir'].config(text='evet' if d['hazir'] else 'hayır', foreground='green' if d['hazir'] else 'red')
        degerler['mod'].config(text=d['mod'])
        degerler['armed'].config(text='ARM' if d['armed'] else 'DISARM', foreground='red' if d['armed'] else 'black')
        degerler['evre'].config(text=evre(d))
        degerler['irtifa'].config(text=f"{d['irtifa']:.1f} m")
        degerler['hava'].config(text=f"{d['hava']:.1f} m/s")
        degerler['gaz'].config(text=f"%{d['gaz']}")
        degerler['gps'].config(text=f"fix {d['gps_fix']}, {d['uydu']} uydu")
        # Düğmeler sadece mantıklı olduklarında açık
        havada = d['armed'] and d['irtifa'] > 15
        acik = {
            'arm': d['hazir'] and not d['armed'],
            'kalkis': d['armed'] and d['mod'] == 'MANUAL' and d['irtifa'] < 2,
            'inis': havada and d['mod'] != 'AUTO',
        }
        for k, b in dugmeler.items():
            b.config(state='normal' if acik[k] and not arac.mesgul else 'disabled')
        # Yeni olayları günlüğe ekle
        while not arac.kayit.empty():
            gunluk.insert('end', arac.kayit.get() + "\n")
            gunluk.see('end')
        kok.after(250, guncelle)

    guncelle()
    kok.mainloop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baglanti', default='udpin:127.0.0.1:14551')
    args = ap.parse_args()
    arac = Arac(args.baglanti)
    threading.Thread(target=arac.calis, daemon=True).start()   # MAVLink arka planda
    arayuz_baslat(arac)                                          # pencere ön planda


if __name__ == '__main__':
    main()
