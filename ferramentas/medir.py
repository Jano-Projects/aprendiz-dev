"""
Medição de desempenho: o Aprendiz ainda roda bem numa máquina fraca?

Uso:
    python ferramentas/medir.py ../aprendiz-addons
    python ferramentas/medir.py ../aprendiz-addons --registro   # + linha para docs/referencia/desempenho.md

O Aprendiz promete rodar "até em máquina muito limitada". Esta ferramenta
transforma a promessa em números, sempre com o mesmo cenário (os addons da
homologação instalados e as 249 perguntas dela), para comparar versões e
máquinas:

    • instalar   → tempo para instalar os addons da loja, do zero
    • banco      → tamanho do aprendiz.db depois disso
    • abertura   → de lançar o processo até o app (API + assistente) pronto,
                   num processo novo (a melhor de 3: mede o app, não o disco frio;
                   a janela do navegador fica de fora)
    • 1ª resposta→ a primeira pergunta depois de abrir (caches vazios)
    • resposta   → tempo por pergunta nas 249: mediana, p95 e máximo
    • memória    → pico de memória (RSS) do processo que abre e responde as
                   249 (o uso normal) e, à parte, o de quem instala os addons

Cada número é comparado com a META (docs/referencia/desempenho.md), pensada
para a máquina de referência: 1 núcleo e 2 GB de RAM (uma VM do VirtualBox
assim reproduz um computador antigo). A ferramenta não falha por meta: ela
informa. Com --estrito, sai com erro se alguma meta estourar (para CI).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

# Metas para a máquina de referência (1 núcleo, 2 GB). Ver docs/referencia/desempenho.md.
METAS = {
    "abertura_s": 6.0,
    "primeira_ms": 1500.0,
    "mediana_ms": 150.0,
    "p95_ms": 600.0,
    "memoria_mb": 300.0,
}


# ---------------------------------------------------------------- medidas do sistema
def pico_memoria_mb() -> float:
    """Pico de memória (RSS) deste processo, em MB, sem dependências extras."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Contadores(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        # Os tipos PRECISAM ser declarados: sem eles, o ctypes passa o HANDLE do
        # processo como int de 32 bits, o Windows 64 bits recebe um identificador
        # cortado, a chamada falha em silêncio e o pico sai 0.
        kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.GetCurrentProcess.argtypes = []
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Contadores), wintypes.DWORD]
        c = Contadores()
        c.cb = ctypes.sizeof(c)
        if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            raise OSError("GetProcessMemoryInfo falhou")
        return c.PeakWorkingSetSize / 2 ** 20
    # Linux: VmHWM ("high water mark") do /proc. O ru_maxrss do getrusage NÃO
    # serve aqui: ele atravessa o exec, e o processo filho herdaria o pico do
    # pai (que instalou os addons), medindo memória que não é dele.
    try:
        for linha in Path("/proc/self/status").read_text().splitlines():
            if linha.startswith("VmHWM:"):
                return int(linha.split()[1]) / 1024
    except OSError:
        pass
    import resource
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return pico / 2 ** 20 if sys.platform == "darwin" else pico / 1024   # macOS: bytes; Linux: KB


def ram_total_gb() -> float | None:
    try:
        if sys.platform == "win32":
            import ctypes

            class Estado(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            e = Estado()
            e.dwLength = ctypes.sizeof(e)
            kernel32 = ctypes.WinDLL("kernel32")
            kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(Estado)]
            kernel32.GlobalMemoryStatusEx.restype = ctypes.c_int
            if not kernel32.GlobalMemoryStatusEx(ctypes.byref(e)):
                return None
            return e.ullTotalPhys / 2 ** 30
        for linha in Path("/proc/meminfo").read_text().splitlines():
            if linha.startswith("MemTotal:"):
                return int(linha.split()[1]) / 2 ** 20
    except (OSError, AttributeError, ValueError):
        pass
    return None


def maquina() -> str:
    ram = ram_total_gb()
    return f"{os.cpu_count()} núcleo(s), {ram:.1f} GB" if ram else f"{os.cpu_count()} núcleo(s)"


# ---------------------------------------------------------------- o processo filho (abertura)
def _filho(caminho_banco: str, busca: str, todas: bool) -> None:
    """
    Roda num processo novo, como o app ao abrir: abre, responde a primeira
    pergunta e, com `todas`, as 249. Devolve tempos e pico de memória.
    """
    from aprendiz.api import criar_app   # o que o app carrega de verdade (FastAPI + assistente)
    from ferramentas.homologar import CASOS
    assistente = criar_app(caminho_banco).state.assistente
    pronto = time.time()                 # relógio de parede: o pai compara com quando lançou
    aberto = time.perf_counter()
    assistente.responder(CASOS[0][1], busca=busca)
    primeira = (time.perf_counter() - aberto) * 1000
    tempos = []
    for caso in CASOS if todas else []:
        t = time.perf_counter()
        assistente.responder(caso[1], busca=busca)
        tempos.append((time.perf_counter() - t) * 1000)
    print(json.dumps({"pronto": pronto, "primeira_ms": primeira, "tempos": tempos,
                      "memoria_mb": pico_memoria_mb()}))


def em_processo_novo(caminho_banco: Path, busca: str, todas: bool = False) -> dict:
    comando = [sys.executable, __file__, "--filho", str(caminho_banco), "--busca", busca]
    lancado = time.time()
    saida = subprocess.run(comando + (["--todas"] if todas else []),
                           capture_output=True, text=True, check=True, cwd=RAIZ)
    dados = json.loads(saida.stdout.strip().splitlines()[-1])
    dados["abertura_s"] = dados.pop("pronto") - lancado
    return dados


# ---------------------------------------------------------------- a medição
def medir(loja: Path, busca: str, rodadas_abertura: int = 3) -> dict:
    from aprendiz.core import Assistente
    from aprendiz.memoria import Banco
    from ferramentas.homologar import ADDONS

    pasta = Path(tempfile.mkdtemp())
    caminho = pasta / "medicao.db"
    assistente = Assistente(Banco(str(caminho)))
    inicio = time.perf_counter()
    for id_ in ADDONS:
        assistente.instalar_addon((loja / "addons" / f"{id_}.aprendiz").read_bytes())
    instalar_s = time.perf_counter() - inicio
    instalar_mb = pico_memoria_mb()
    del assistente

    aberturas = [em_processo_novo(caminho, busca) for _ in range(rodadas_abertura)]
    melhor = min(aberturas, key=lambda a: a["abertura_s"])
    uso = em_processo_novo(caminho, busca, todas=True)
    tempos = sorted(uso["tempos"])
    return {
        "instalar_s": instalar_s,
        "banco_mb": caminho.stat().st_size / 2 ** 20,
        "abertura_s": melhor["abertura_s"],
        "primeira_ms": melhor["primeira_ms"],
        "mediana_ms": statistics.median(tempos),
        "p95_ms": tempos[int(len(tempos) * 0.95) - 1],
        "maximo_ms": tempos[-1],
        "memoria_mb": uso["memoria_mb"],
        "memoria_instalar_mb": instalar_mb,
        "perguntas": len(tempos),
    }


def relatorio(r: dict) -> tuple[str, list[str]]:
    linhas, estouros = [], []

    def linha(rotulo: str, valor: str, chave: str | None = None, numero: float | None = None) -> None:
        marca = ""
        if chave:
            ok = numero <= METAS[chave]
            marca = f"  {'ok ' if ok else 'ACIMA'} (meta ≤ {METAS[chave]:g})"
            if not ok:
                estouros.append(rotulo)
        linhas.append(f"  {rotulo:<22}{valor:>14}{marca}")

    linha("instalar addons", f"{r['instalar_s']:.1f} s")
    linha("banco", f"{r['banco_mb']:.1f} MB")
    linha("abertura", f"{r['abertura_s']:.2f} s", "abertura_s", r["abertura_s"])
    linha("1ª resposta", f"{r['primeira_ms']:.0f} ms", "primeira_ms", r["primeira_ms"])
    linha("resposta (mediana)", f"{r['mediana_ms']:.0f} ms", "mediana_ms", r["mediana_ms"])
    linha("resposta (p95)", f"{r['p95_ms']:.0f} ms", "p95_ms", r["p95_ms"])
    linha("resposta (máximo)", f"{r['maximo_ms']:.0f} ms")
    linha("memória (uso)", f"{r['memoria_mb']:.0f} MB", "memoria_mb", r["memoria_mb"])
    linha("memória (instalando)", f"{r['memoria_instalar_mb']:.0f} MB")
    return "\n".join(linhas), estouros


def linha_de_registro(r: dict, busca: str) -> str:
    """A linha da tabela de docs/referencia/desempenho.md, pronta para colar."""
    import datetime

    import aprendiz
    from ferramentas.homologar import sistema
    return (f"| {datetime.date.today():%Y-%m-%d} | {aprendiz.__version__} | {sistema()} | {maquina()} | "
            f"{platform.python_version()} | {busca} | {r['instalar_s']:.1f} s | {r['abertura_s']:.2f} s | "
            f"{r['primeira_ms']:.0f} ms | {r['mediana_ms']:.0f} / {r['p95_ms']:.0f} ms | "
            f"{r['memoria_mb']:.0f} MB | {r['banco_mb']:.1f} MB |")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("loja", type=Path, nargs="?")
    ap.add_argument("--busca", default="calibrado")
    ap.add_argument("--registro", action="store_true",
                    help="imprime a linha para a tabela de docs/referencia/desempenho.md")
    ap.add_argument("--estrito", action="store_true", help="sai com erro se alguma meta estourar")
    ap.add_argument("--json", action="store_true", help="só os números, em JSON")
    ap.add_argument("--filho", help=argparse.SUPPRESS)
    ap.add_argument("--todas", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.filho:
        _filho(args.filho, args.busca, args.todas)
        return
    if not args.loja:
        ap.error("informe a pasta da loja de addons (ex.: ../aprendiz-addons)")

    print(f"Medindo em {maquina()}, Python {platform.python_version()}, busca {args.busca}…", flush=True)
    r = medir(args.loja, args.busca)
    if args.json:
        print(json.dumps(r, indent=2))
        return
    texto, estouros = relatorio(r)
    print(texto)
    print(f"\n{'todas as metas ok' if not estouros else 'acima da meta: ' + ', '.join(estouros)}"
          f"  (metas para 1 núcleo e 2 GB; ver docs/referencia/desempenho.md)")
    if args.registro:
        print("\n" + linha_de_registro(r, args.busca))
    sys.exit(1 if args.estrito and estouros else 0)


if __name__ == "__main__":
    main()
