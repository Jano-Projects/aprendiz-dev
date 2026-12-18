"""
Conferir as perguntas sem resposta (2.25) contra a fonte de um addon.

O Aprendiz anota o que não soube responder no modo ferramenta, e o dono
exporta um .txt (Configurações → Perguntas sem resposta). Quem mantém o
addon copia as linhas P: para o perguntas.txt e roda isto para ver quais
passaram a ter resposta, ANTES de gerar o .aprendiz:

    python ferramentas/conferir_pendencias.py perguntas-sem-resposta.txt \\
        --fonte ../aprendiz-addons/fontes/aplicacao-calculadora-rtc

O addon é montado direto da pasta-fonte, na memória; nada é gravado. A
ferramenta de cada pergunta vem da linha "# ==== <ferramenta>" do arquivo, e
o manifesto dela, de tests/dados/ponte (ou de --manifestos).

Para cada pergunta, mostra o assunto (F:) que respondeu ou "SEM RESPOSTA".
Quem decide se o assunto é o certo é você: uma pergunta respondida pelo F:
errado precisa de linhas P: no F: certo, e não de mais linhas no errado.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "ferramentas"))

from criar_addon import ler_perguntas  # noqa: E402

from aprendiz.addons.pacote import ErroAddon, criar_pacote  # noqa: E402
from aprendiz.capacidades.ponte import Ponte  # noqa: E402
from aprendiz.core import Assistente  # noqa: E402
from aprendiz.memoria import Banco  # noqa: E402
from aprendiz.memoria.banco import teia_de  # noqa: E402

ESSENCIAIS = ["compreensao-portugues", "dialogo-portugues", "vetores-portugues", "portugues-brasil"]
_GRUPO = re.compile(r"^# ==== (\S+)")


def ler_arquivo(caminho: Path) -> list[tuple[str, str]]:
    """[(ferramenta, pergunta)] das linhas P: do arquivo exportado."""
    perguntas, ferramenta = [], None
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        grupo = _GRUPO.match(linha)
        if grupo:
            ferramenta = grupo[1]
        elif linha.startswith("P:") and ferramenta:
            perguntas.append((ferramenta, linha[2:].strip()))
    return perguntas


def montar(fonte: Path, loja: Path, manifestos: Path, pasta: Path) -> Assistente:
    assistente = Assistente(Banco(pasta / "conferir.db"))
    for nome in ESSENCIAIS:
        arquivo = loja / "addons" / f"{nome}.aprendiz"
        if arquivo.exists():
            assistente.instalar_addon(arquivo.read_bytes())
    manifesto = json.loads((fonte / "manifesto.json").read_text(encoding="utf-8"))
    for campo in ("formato", "classificacao", "ferramenta"):
        manifesto.pop(campo, None)
    try:
        assistente.instalar_addon(criar_pacote(manifesto, ler_perguntas(fonte / "perguntas.txt")))
    except ErroAddon as erro:
        raise SystemExit(f"Addon inválido: {erro}")
    assistente.ponte = Ponte(pastas=[manifestos], execucao=pasta)
    assistente.ligar_pendencias(False)
    return assistente


def main() -> None:
    parser = argparse.ArgumentParser(description="Confere as perguntas sem resposta contra a fonte de um addon.")
    parser.add_argument("arquivo", type=Path, help="o .txt exportado pelo Aprendiz")
    parser.add_argument("--fonte", type=Path, required=True, help="pasta-fonte do addon (com perguntas.txt)")
    parser.add_argument("--loja", type=Path, default=RAIZ.parent / "aprendiz-addons",
                        help="loja com os addons de português (padrão: ../aprendiz-addons)")
    parser.add_argument("--manifestos", type=Path, default=RAIZ / "tests" / "dados" / "ponte",
                        help="pasta com o manifesto da ferramenta (padrão: tests/dados/ponte)")
    args = parser.parse_args()

    perguntas = ler_arquivo(args.arquivo)
    if not perguntas:
        raise SystemExit("Nenhuma linha P: com ferramenta no arquivo (é o .txt exportado pelo Aprendiz?).")
    with tempfile.TemporaryDirectory() as pasta:
        assistente = montar(args.fonte, args.loja, args.manifestos, Path(pasta))
        respondidas = 0
        for ferramenta, pergunta in perguntas:
            meta = assistente.responder(pergunta, None, ferramenta=ferramenta)["mensagem"]["meta"]
            refs = [(teia_de(assistente.banco.obter_conhecimento(f["id"])) or {}).get("ref") or f["titulo"]
                    for f in meta.get("fontes") or []]
            certo = meta["tipo"] == "conhecimento" and not meta.get("sem_resposta")
            respondidas += certo
            situacao = ", ".join(refs) if certo else {"incerto": f"SEM CERTEZA ({', '.join(refs)})",
                                                     "ferramenta": "VIROU COMANDO"}.get(meta["tipo"], "SEM RESPOSTA")
            if meta.get("sem_resposta") and meta["tipo"] == "conhecimento":
                situacao = f"EM PARTE ({', '.join(refs)}; faltou: {'; '.join(meta['sem_resposta'])})"
            print(f"[{'ok' if certo else '--'}] {pergunta}\n       → {situacao}")
    print(f"\n{respondidas} de {len(perguntas)} com resposta. Confira se cada uma veio do assunto (F:) certo.")


if __name__ == "__main__":
    main()
