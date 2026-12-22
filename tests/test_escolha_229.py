"""
"Você quis dizer…?" (2.29): na dúvida, o Aprendiz mostra até 3 opções; a que a
pessoa escolhe é respondida na hora e fica lembrada para a mesma pergunta.
"""

from __future__ import annotations

import pytest

from aprendiz.addons.pacote import criar_pacote
from aprendiz.core.assistente import Assistente

FRAGMENTOS = [
    {"pergunta": "como apagar dados da tabela", "conteudo": "Use DELETE com WHERE."},
    {"pergunta": "como apagar um arquivo no terminal", "conteudo": "Use o comando rm."},
    {"pergunta": "como apagar a tela do terminal", "conteudo": "Use o comando clear."},
    {"pergunta": "como apagar uma coluna", "conteudo": "Use ALTER TABLE."},
]
PERGUNTA = "queria apagar a tabela velha"


def _addon(versao="1.0.0"):
    return criar_pacote({"id": "apagar-teste", "nome": "Apagar", "versao": versao}, FRAGMENTOS)


@pytest.fixture
def base(assistente, monkeypatch):
    assistente.instalar_addon(_addon())
    # A dúvida em si é testada em test_incerteza_229.py; aqui, só o que vem depois dela.
    monkeypatch.setattr(Assistente, "_sem_certeza", lambda self, consulta, topo, busca:
                        "velha" in consulta.normalizado and bool(topo.conhecimento.get("addon_id")))
    return assistente


def _perguntar(a, texto=PERGUNTA, **k):
    return a.responder(texto, busca="bm25", **k)


def _opcoes(r):
    return r["mensagem"]["meta"].get("opcoes") or []


def test_na_duvida_mostra_ate_tres_opcoes(base):
    r = _perguntar(base)
    m = r["mensagem"]
    assert m["meta"]["tipo"] == "incerto" and len(_opcoes(r)) == 3
    assert "Você quis dizer:" in m["texto"] and f"1. {_opcoes(r)[0]['titulo']}" in m["texto"]


def test_clique_responde_e_fica_lembrado(base):
    r = _perguntar(base)
    segunda = _opcoes(r)[1]
    clique = _perguntar(base, segunda["titulo"], conversa_id=r["conversa_id"],
                        escolha={"mensagem_id": r["mensagem"]["id"], "conhecimento_id": segunda["id"]})
    meta = clique["mensagem"]["meta"]
    assert meta["tipo"] == "conhecimento" and meta["fontes"][0]["id"] == segunda["id"]
    assert meta["pergunta"] == PERGUNTA          # 👎 e Corrigir valem para a pergunta original
    de_novo = _perguntar(base, PERGUNTA + "?")   # outra conversa, com interrogação
    assert de_novo["mensagem"]["meta"]["fontes"][0]["id"] == segunda["id"]
    assert base.banco.contar_avaliacoes()["certos"] == 1


@pytest.mark.parametrize("resposta,indice", [("2", 1), ("a segunda", 1), ("o primeiro", 0), ("opção 3", 2)])
def test_responder_com_o_numero(base, resposta, indice):
    r = _perguntar(base)
    m = _perguntar(base, resposta, conversa_id=r["conversa_id"])["mensagem"]
    assert m["meta"]["fontes"][0]["id"] == _opcoes(r)[indice]["id"]


def test_nenhuma_dessas_nao_ensina_nada(base):
    r = _perguntar(base)
    m = _perguntar(base, "nenhuma dessas", conversa_id=r["conversa_id"])["mensagem"]
    assert m["meta"]["tipo"] == "desconhecido" and m["meta"]["pergunta"] == PERGUNTA
    assert base.banco.contar_avaliacoes()["total"] == 0 and _opcoes(_perguntar(base))


def test_numero_sem_opcoes_antes_nao_e_escolha(base):
    assert "Escolha" not in [e["nome"] for e in _perguntar(base, "2")["mensagem"]["meta"]["explicacao"]["etapas"]]


def test_nao_gostei_esquece_a_escolha(base):
    r = _perguntar(base)
    m = _perguntar(base, "1", conversa_id=r["conversa_id"])["mensagem"]
    base.avaliar(m["id"], util=False)
    assert _opcoes(_perguntar(base))


def test_a_escolha_sobrevive_a_atualizacao_do_addon(base):
    r = _perguntar(base)
    titulo = _opcoes(r)[1]["titulo"]
    _perguntar(base, "2", conversa_id=r["conversa_id"])
    base.instalar_addon(_addon("1.0.1"))         # os fragmentos ganham ids novos
    assert _perguntar(base)["mensagem"]["meta"]["fontes"][0]["titulo"] == titulo


def test_o_que_o_dono_ensinou_vem_antes_da_escolha(base):
    r = _perguntar(base)
    _perguntar(base, "1", conversa_id=r["conversa_id"])
    base.ensinar("Chame o suporte.", pergunta=PERGUNTA)
    assert "suporte" in _perguntar(base)["mensagem"]["texto"]


def test_so_aceita_opcao_que_a_mensagem_ofereceu(base):
    r = _perguntar(base)
    fora = next(d["id"] for d in base.banco.todos_conhecimentos() if d["id"] not in {o["id"] for o in _opcoes(r)})
    with pytest.raises(ValueError):
        _perguntar(base, "x", escolha={"mensagem_id": r["mensagem"]["id"], "conhecimento_id": fora})


def test_opcoes_nao_recebem_avaliacao(base):
    r = _perguntar(base)
    with pytest.raises(ValueError):
        base.avaliar(r["mensagem"]["id"], util=True)
