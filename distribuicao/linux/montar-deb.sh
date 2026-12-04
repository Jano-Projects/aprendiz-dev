#!/bin/sh
# ==========================================================================
#  Aprendiz — gera o pacote .deb (Debian, Ubuntu, Mint...)
#     -> saida/aprendiz_<versão>_amd64.deb
#  Instalar:  sudo apt install ./aprendiz_<versão>_amd64.deb   (ou dois cliques no arquivo)
#  Precisa de: dpkg-deb e o executável já gerado (bash distribuicao/empacotar.sh)
# ==========================================================================
set -e
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
VERSAO="$(sh "$RAIZ/distribuicao/linux/versao.sh")"
MANTENEDOR="${APRENDIZ_MANTENEDOR:-Projeto Jano <noreply@github.com>}"
TMP="$RAIZ/build/deb/aprendiz_${VERSAO}_amd64"
rm -rf "$TMP"; mkdir -p "$TMP/DEBIAN" "$RAIZ/saida"
sh "$RAIZ/distribuicao/linux/preparar-arvore.sh" "$TMP"

TAMANHO=$(du -sk "$TMP/usr" | cut -f1)
cat > "$TMP/DEBIAN/control" <<CTRL
Package: aprendiz
Version: $VERSAO
Architecture: amd64
Section: utils
Priority: optional
Installed-Size: $TAMANHO
Recommends: xdg-utils
Suggests: chromium | google-chrome-stable | microsoft-edge-stable
Maintainer: $MANTENEDOR
Homepage: https://github.com/Jano-Projects/aprendiz-dev
Description: Aprendiz - assistente pessoal local e offline
 Assistente pessoal que roda no proprio computador, sem internet, e responde
 com o que o dono ensina. Interface de chat, addons de linguagem da loja
 oficial e integracao com as ferramentas do Projeto Jano (Ponte Jano).
 O programa ja traz o proprio Python: nao precisa instalar nada a parte.
CTRL
for s in postinst postrm; do
  printf '#!/bin/sh\nset -e\ncommand -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true\ncommand -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true\n' > "$TMP/DEBIAN/$s"
  chmod 755 "$TMP/DEBIAN/$s"
done
# Ponte Jano: avisa a máquina inteira (/usr/share/jano/ferramentas) que o Aprendiz está instalado,
# para as ferramentas de qualquer usuário mostrarem o botão "Perguntar ao Aprendiz"
echo '/usr/lib/aprendiz/Aprendiz --registrar-ponte >/dev/null 2>&1 || true' >> "$TMP/DEBIAN/postinst"
printf '#!/bin/sh\nset -e\nif [ "$1" = remove ]; then /usr/lib/aprendiz/Aprendiz --remover-ponte >/dev/null 2>&1 || true; fi\n' > "$TMP/DEBIAN/prerm"
chmod 755 "$TMP/DEBIAN/prerm"
dpkg-deb --root-owner-group -Zxz --build "$TMP" "$RAIZ/saida/aprendiz_${VERSAO}_amd64.deb"
echo "pronto: saida/aprendiz_${VERSAO}_amd64.deb"
