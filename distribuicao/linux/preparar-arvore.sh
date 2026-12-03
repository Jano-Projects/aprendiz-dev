#!/bin/sh
# ==========================================================================
#  Monta a árvore de arquivos dos pacotes Linux em <destino> (usada pelo .deb e pelo .rpm):
#    /usr/lib/aprendiz/                    o executável do PyInstaller (dist/Aprendiz)
#    /usr/bin/aprendiz                     o lançador
#    /usr/share/applications/aprendiz.desktop   o atalho do menu
#    /usr/share/icons/hicolor/<N>x<N>/apps/aprendiz.png e scalable/apps/aprendiz.svg
#  Antes, gere o executável: bash distribuicao/empacotar.sh
# ==========================================================================
set -e
DEST="$1"
[ -n "$DEST" ] || { echo "uso: preparar-arvore.sh <destino>"; exit 1; }
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
[ -x "$RAIZ/dist/Aprendiz/Aprendiz" ] || { echo "falta dist/Aprendiz: rode antes distribuicao/empacotar.sh"; exit 1; }

install -d "$DEST/usr/lib" "$DEST/usr/bin" "$DEST/usr/share/applications" "$DEST/usr/share/doc/aprendiz"
rm -rf "$DEST/usr/lib/aprendiz"
cp -a "$RAIZ/dist/Aprendiz" "$DEST/usr/lib/aprendiz"
chmod -R u+rwX,go+rX,go-w "$DEST/usr/lib/aprendiz"
install -m 755 "$RAIZ/distribuicao/linux/aprendiz" "$DEST/usr/bin/aprendiz"
install -m 644 "$RAIZ/distribuicao/linux/aprendiz.desktop" "$DEST/usr/share/applications/aprendiz.desktop"
for n in 16 24 32 48 64 128 256 512; do
  install -D -m 644 "$RAIZ/distribuicao/icone/png/aprendiz-$n.png" "$DEST/usr/share/icons/hicolor/${n}x${n}/apps/aprendiz.png"
done
install -D -m 644 "$RAIZ/distribuicao/icone/aprendiz.svg" "$DEST/usr/share/icons/hicolor/scalable/apps/aprendiz.svg"
install -m 644 "$RAIZ/LICENSE" "$DEST/usr/share/doc/aprendiz/copyright"
install -m 644 "$RAIZ/README.md" "$DEST/usr/share/doc/aprendiz/README.md"
