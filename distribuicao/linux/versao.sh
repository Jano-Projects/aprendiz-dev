#!/bin/sh
# Versão do Aprendiz, lida do único lugar onde ela é definida: __version__ em aprendiz/__init__.py
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
sed -n 's/^__version__ = "\([^"]*\)".*/\1/p' "$RAIZ/aprendiz/__init__.py"
