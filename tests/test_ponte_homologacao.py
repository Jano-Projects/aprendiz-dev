"""
Homologação das conversas no modo ferramenta (2.17), contra os addons REAIS da loja.

Roda junto da homologação da loja (pytest --loja ../aprendiz-addons). As frases ficam em
tests/dados/ponte/casos.json e os manifestos das ferramentas, em tests/dados/ponte/<id>.json
(cópia do que cada ferramenta grava ao abrir; atualize a cópia quando o manifesto mudar).

Nenhuma ferramenta está aberta aqui: um comando reconhecido termina em "não está aberta",
e o que se confere é QUAL ação o Aprendiz escolheu (e com quais valores). Assim, uma versão
não sai se:
  - um comando deixar de ser reconhecido (ou virar outra ação);
  - uma dúvida passar a virar comando (nenhuma pode);
  - as respostas das dúvidas, com o addon da ferramenta, caírem abaixo do piso;
  - a divisão de vários comandos ou a repetição/correção mudar.
"""

import json
from pathlib import Path

import pytest

from aprendiz.capacidades.ponte import Ponte
from aprendiz.core import Assistente
from aprendiz.memoria import Banco

pytestmark = pytest.mark.loja

DADOS = Path(__file__).parent / "dados" / "ponte"
CASOS = json.loads((DADOS / "casos.json").read_text(encoding="utf-8"))
FERRAMENTAS = [f for f in CASOS if not f.startswith("_")]
ESSENCIAIS = ["compreensao-portugues", "dialogo-portugues", "vetores-portugues", "portugues-brasil"]


@pytest.fixture(scope="module")
def assistente(pasta_loja, tmp_path_factory):
    pasta = tmp_path_factory.mktemp("ponte")
    a = Assistente(Banco(pasta / "homologacao.db"))
    addons = Path(pasta_loja) / "addons"
    manifestos = [json.loads((DADOS / f"{f}.json").read_text(encoding="utf-8")) for f in FERRAMENTAS]
    for nome in ESSENCIAIS + [m["addon_recomendado"] for m in manifestos if m.get("addon_recomendado")]:
        arquivo = addons / f"{nome}.aprendiz"
        if arquivo.exists():
            a.instalar_addon(arquivo.read_bytes())
    a.ponte = Ponte(pastas=[DADOS], execucao=pasta)
    return a


def _ponte_da_resposta(resposta: dict) -> dict | None:
    """Os dados da etapa "Ponte" da resposta (a ação escolhida e os valores), ou None."""
    for etapa in resposta["meta"]["explicacao"]["etapas"]:
        if etapa.get("nome") == "Ponte":
            return etapa.get("dados") or {}
    return None


def _falar(assistente, ferramenta, frase, conversa=None):
    r = assistente.responder(frase, conversa, ferramenta=ferramenta)
    return r["conversa_id"], r["mensagem"]


@pytest.mark.parametrize("ferramenta,frase,acao", [
    (f, frase, acao) for f in FERRAMENTAS for frase, acao in CASOS[f]["comandos"]])
def test_comando_vira_a_acao_certa(assistente, ferramenta, frase, acao):
    _, msg = _falar(assistente, ferramenta, frase)
    dados = _ponte_da_resposta(msg)
    assert msg["meta"]["tipo"] == "ferramenta" and dados and dados.get("acao") == acao, \
        f"{frase!r} → {msg['meta']['tipo']} {dados and dados.get('acao')} (esperado {acao})"


@pytest.mark.parametrize("ferramenta", FERRAMENTAS)
def test_duvidas_nao_viram_comando_e_sao_respondidas(assistente, ferramenta):
    casos = CASOS[ferramenta]
    viraram, erradas = [], []
    for frase, trecho in casos["duvidas"]:
        _, msg = _falar(assistente, ferramenta, frase)
        if msg["meta"]["tipo"] == "ferramenta":
            viraram.append(frase)
        elif trecho and trecho not in msg["texto"]:
            erradas.append(frase)
    assert not viraram, f"dúvidas lidas como comando: {viraram}"
    certas = len(casos["duvidas"]) - len(erradas)
    assert certas >= casos["piso_duvidas"], f"{certas} certas (piso {casos['piso_duvidas']}); erradas: {erradas}"


@pytest.mark.parametrize("ferramenta,frase,acoes", [
    (f, frase, acoes) for f in FERRAMENTAS for frase, acoes in CASOS[f]["varios"]])
def test_varios_comandos_numa_frase(assistente, ferramenta, frase, acoes):
    assistente.ponte.frases_do_dono = {}
    pedidos = assistente.ponte.dividir(frase, ferramenta)
    assert (None if pedidos is None else [p.acao for p in pedidos]) == acoes


@pytest.mark.parametrize("ferramenta,primeira,segunda,acao,valores", [
    (f, *caso) for f in FERRAMENTAS for caso in CASOS[f]["sequencias"]])
def test_repetir_e_corrigir(assistente, ferramenta, primeira, segunda, acao, valores):
    conversa, _ = _falar(assistente, ferramenta, primeira)
    _, msg = _falar(assistente, ferramenta, segunda, conversa)
    dados = _ponte_da_resposta(msg)
    if acao is None:
        assert msg["meta"]["tipo"] != "ferramenta", f"{segunda!r} não devia repetir o pedido"
        return
    assert dados and dados.get("acao") == acao, f"{segunda!r} → {dados}"
    for nome, valor in valores.items():
        assert dados["parametros"].get(nome) == valor, f"{segunda!r}: {nome} = {dados['parametros'].get(nome)}"
