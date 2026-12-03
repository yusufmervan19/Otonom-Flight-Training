#!/usr/bin/env bash
# macOS: osrf/simulation'ın hazır paketleri (bottle) bazen homebrew-core'daki kütüphanelerin
# ESKİ sürümüne bağlı derlenmiş oluyor (ör. libprotobuf.36.0.0.dylib ararken kurulu olan 36.2).
# Belirti:  gz sim -> "Library not loaded: .../libprotobuf.36.0.0.dylib"
#           veya eklenti derlerken "Protobuf C++ gencode is built with an incompatible version"
#
# Bu betik tüm Gazebo kütüphanelerini tarar, bağlı olduğu dosyası eksik olan paketleri bulur
# ve onları bağımlılık sırasıyla kaynaktan yeniden derler. Sorun yoksa hiçbir şey yapmaz.
# "brew upgrade" sonrası Gazebo bozulursa tekrar çalıştır, sonra eklentiyi de yeniden derle:
#   kurulum/macos_gz_onar.sh && kurulum/kaynaklar.sh
set -euo pipefail
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
CELLAR="$(brew --cellar)"

bozuk_paketler() {
  find "$CELLAR"/gz-* "$CELLAR"/sdformat* -name "*.dylib" -type f 2>/dev/null | while read -r f; do
    otool -L "$f" | tail -n +2 | awk '{print $1}' | grep "^$(brew --prefix)" | while read -r d; do
      [ -e "$d" ] || { echo "$f" | sed -E "s|^$CELLAR/([^/]+)/.*|\1|"; break; }
    done
  done | sort -u
}

echo ">> Gazebo kütüphaneleri taranıyor..."
BOZUK=$(bozuk_paketler)
# gz-launch7: proje "gz launch" kullanmıyor ve kaynaktan derlenemeyebiliyor -> atla
BOZUK=$(echo "$BOZUK" | grep -v '^gz-launch' || true)
if [ -z "$BOZUK" ]; then echo ">> Sorun yok."; exit 0; fi
echo ">> Yeniden derlenecek: $(echo $BOZUK)"

# Bağımlılık sırası: önce mesajlar/iletişim, sonra bunlara bağlı olanlar
SIRA="gz-msgs10 gz-transport13 gz-fuel-tools9 gz-physics7 gz-rendering8 gz-gui8 gz-sensors8 gz-sim8"
# gz-msgs10'un başlık dosyaları da protobuf sürümüne kilitli; diğerleri bozuksa o da derlenmeli
DERLE=""
for p in $SIRA; do
  if [ "$p" = gz-msgs10 ] || echo "$BOZUK" | grep -qx "$p"; then DERLE="$DERLE $p"; fi
done
for p in $DERLE; do
  echo ">> $p kaynaktan derleniyor..."
  brew reinstall --build-from-source "osrf/simulation/$p"
done

KALAN=$(bozuk_paketler | grep -v '^gz-launch' || true)
if [ -n "$KALAN" ]; then
  echo "UYARI: hâlâ eksik kütüphanesi olan paketler var: $(echo $KALAN)"
  echo "Bunları elle derle: brew reinstall --build-from-source osrf/simulation/<paket>"
  exit 1
fi
echo ">> Onarım tamam."
