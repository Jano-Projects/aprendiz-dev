"""
Homologação das perguntas complexas (2.24), contra os addons REAIS da loja.

Roda junto da homologação da loja (pytest --loja ../aprendiz-addons). As perguntas ficam em
tests/dados/raciocinio/casos.json. Confere-se o ASSUNTO de cada resposta (as fontes), e não
palavras dela: uma resposta errada pode conter a palavra certa. Uma versão não sai se:
  - menos perguntas do que o piso tiverem todos os assuntos e nenhum intruso;
  - mais respostas do que o teto trouxerem um assunto no lugar de outro, com cara de certeza
    (pior do que dizer que não sabe);
  - uma dúvida virar comando da ferramenta;
  - o addon disser que acompanha uma versão da ferramenta diferente da homologada aqui.
"""

import json
import os
from pathlib import Path

import pytest

from aprendiz.capacidades.ponte import Ponte
from aprendiz.core import Assistente
from aprendiz.memoria import Banco
from aprendiz.memoria.banco import teia_de

pytestmark = pytest.mark.loja

DADOS = Path(__file__).parent / "dados"
CASOS = {f: c for f, c in json.loads((DADOS / "raciocinio" / "casos.json").read_text(encoding="utf-8")).items()
         if not f.startswith("_")}
ESSENCIAIS = ["compreensao-portugues", "dialogo-portugues", "vetores-portugues", "portugues-brasil"]
# (ferramenta, lote): (piso de respostas certas, teto de respostas trocadas)
PISOS = {("calculadora-rtc", "ajuste"): (92, 1), ("calculadora-rtc", "inedito"): (5, 2),
         ("jasperlivre", "ajuste"): (49, 1)}


@pytest.fixture(scope="module")
def assistente(pasta_loja, tmp_path_factory):
    pasta = tmp_path_factory.mktemp("raciocinio")
    a = Assistente(Banco(pasta / "homologacao.db"))
    for nome in ESSENCIAIS + [f"aplicacao-{f}" for f in CASOS]:
        arquivo = Path(pasta_loja) / "addons" / f"{nome}.aprendiz"
        if arquivo.exists():               # os de norma são gerados à parte e podem não estar no clone
            a.instalar_addon(arquivo.read_bytes())
    a.ponte = Ponte(pastas=[DADOS / "ponte"], execucao=pasta)
    return a


def _versao_acompanhada(pasta_loja, ferramenta: str) -> str | None:
    arquivo = Path(pasta_loja) / "fontes" / f"aplicacao-{ferramenta}" / "manifesto.json"
    if not arquivo.exists():
        return None
    return (json.loads(arquivo.read_text(encoding="utf-8")).get("ferramenta") or {}).get("versao")


def _avaliar(assistente, ferramenta: str, caso: dict) -> str:
    """ "certa", "trocada" (outro assunto com cara de certeza) ou "incompleta" (falta algo, ou diz que não sabe)."""
    meta = assistente.responder(caso["pergunta"], None, ferramenta=ferramenta)["mensagem"]["meta"]
    assert meta["tipo"] != "ferramenta", f"dúvida lida como comando: {caso['pergunta']}"
    refs = set() if meta["tipo"] == "desconhecido" else {
        (teia_de(assistente.banco.obter_conhecimento(f["id"])) or {}).get("ref") for f in meta["fontes"]}
    pedidos = [set(a.split("|")) for a in caso["assuntos"]]
    intrusos = refs - set(caso["aceita"]) - set().union(*pedidos)
    falta = [p for p in pedidos if not p & refs]
    if not falta and not intrusos:
        return "certa"
    return "trocada" if intrusos and (falta or not pedidos) and meta["tipo"] == "conhecimento" else "incompleta"


def _loja_atrasada(pasta_loja, ferramenta: str) -> str | None:
    """
    Na publicação, o app vai para a main antes da loja: a Homologação disparada por esse push vê o addon da
    versão anterior da ferramenta. Com HOMOLOGACAO_LOJA_ATRASADA=1 (só no push, pelo workflow), esse caso é
    pulado com o motivo; a Homologação disparada antes da tag, já com a loja nova, confere tudo (2.26).
    """
    if os.environ.get("HOMOLOGACAO_LOJA_ATRASADA") != "1":
        return None
    declarada = _versao_acompanhada(pasta_loja, ferramenta)
    homologada = json.loads((DADOS / "ponte" / f"{ferramenta}.json").read_text(encoding="utf-8"))["versao"]
    if not declarada or declarada.split(".")[:2] != homologada.split(".")[:2]:
        return (f"a loja ainda tem o addon da {declarada or 'versão anterior'} e a homologação usa o manifesto da "
                f"{homologada}: a Homologação antes da tag confere, com a loja nova")
    return None


@pytest.mark.parametrize("ferramenta,lote", list(PISOS))
def test_perguntas_complexas(assistente, pasta_loja, ferramenta, lote):
    if ferramenta == "calculadora-rtc" and not _versao_acompanhada(pasta_loja, ferramenta):
        pytest.skip("a loja ainda tem o addon anterior ao raciocínio (o app é publicado antes dela)")
    atrasada = _loja_atrasada(pasta_loja, ferramenta)
    if atrasada:
        pytest.skip(atrasada)
    resultado = {c["pergunta"]: _avaliar(assistente, ferramenta, c) for c in CASOS[ferramenta] if c["lote"] == lote}
    piso, teto = PISOS[ferramenta, lote]
    certas = [p for p, r in resultado.items() if r == "certa"]
    trocadas = [p for p, r in resultado.items() if r == "trocada"]
    outras = [p for p, r in resultado.items() if r == "incompleta"]
    print(f"{ferramenta} · {lote}: {len(certas)} de {len(resultado)} certas, {len(trocadas)} trocadas")
    assert len(certas) >= piso, f"{len(certas)} certas (piso {piso}); incompletas: {outras}; trocadas: {trocadas}"
    assert len(trocadas) <= teto, f"{len(trocadas)} trocadas (teto {teto}): {trocadas}"


@pytest.mark.parametrize("ferramenta", list(CASOS))
def test_addon_acompanha_a_versao_da_ferramenta(pasta_loja, ferramenta):
    """Versão nova da ferramenta: atualize o manifesto de tests/dados/ponte e reveja o addon."""
    declarada = _versao_acompanhada(pasta_loja, ferramenta)
    if not declarada:
        pytest.skip("o addon ainda não diz que versão da ferramenta acompanha")
    atrasada = _loja_atrasada(pasta_loja, ferramenta)
    if atrasada:
        pytest.skip(atrasada)
    homologada = json.loads((DADOS / "ponte" / f"{ferramenta}.json").read_text(encoding="utf-8"))["versao"]
    assert declarada.split(".")[:2] == homologada.split(".")[:2], \
        f"o addon trata da {declarada} e a homologação usa o manifesto da {homologada}"
