#!/bin/sh
# ==========================================================================
#  Aprendiz — gera o pacote .rpm (Fedora, openSUSE, RHEL...)
#     -> saida/aprendiz-<versão>-1.x86_64.rpm
#  Instalar:  sudo dnf install ./aprendiz-<versão>-1.x86_64.rpm
#  Precisa de: rpmbuild (pacote rpm) e o executável já gerado (bash distribuicao/empacotar.sh)
# ==========================================================================
set -e
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
VERSAO="$(sh "$RAIZ/distribuicao/linux/versao.sh")"
TOPO="$RAIZ/build/rpm"
rm -rf "$TOPO"; mkdir -p "$TOPO" "$RAIZ/saida"
rpmbuild -bb --quiet \
  --define "_topdir $TOPO" --define "versao $VERSAO" --define "raiz $RAIZ" --define "dist %{nil}" \
  "$RAIZ/distribuicao/linux/aprendiz.spec"
cp "$TOPO"/RPMS/x86_64/aprendiz-"$VERSAO"-1.x86_64.rpm "$RAIZ/saida/"
echo "pronto: saida/aprendiz-$VERSAO-1.x86_64.rpm"
