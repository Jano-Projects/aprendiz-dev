#!/usr/bin/env python3
"""
Gera os ícones dos instaladores a partir de aprendiz.svg (o mesmo desenho da interface).

    png/aprendiz-<N>.png   16 a 512 px (o menu do Linux usa vários tamanhos)
    aprendiz.ico           Windows (executável, instalador e atalhos)

Precisa de rsvg-convert (pacote librsvg2-bin no Debian/Ubuntu, librsvg2-tools no Fedora) e
Pillow (pip install pillow). Os arquivos gerados já estão no repositório: só rode de novo se o
desenho mudar.
"""
import pathlib
import subprocess

from PIL import Image

AQUI = pathlib.Path(__file__).resolve().parent
SVG = AQUI / "aprendiz.svg"
TAMANHOS = [16, 24, 32, 48, 64, 128, 256, 512]


def main() -> None:
    (AQUI / "png").mkdir(exist_ok=True)
    for n in TAMANHOS:
        subprocess.run(["rsvg-convert", "-w", str(n), "-h", str(n), str(SVG),
                        "-o", str(AQUI / "png" / f"aprendiz-{n}.png")], check=True)
    maior = Image.open(AQUI / "png" / "aprendiz-256.png")
    maior.save(AQUI / "aprendiz.ico", sizes=[(n, n) for n in TAMANHOS if n <= 256])
    print("ícones gerados em", AQUI)


if __name__ == "__main__":
    main()
