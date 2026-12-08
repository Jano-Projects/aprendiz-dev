"""
Esquecer e corrigir pelo chat (2.20): "esquece a senha do wifi" pede
confirmação antes de apagar; "na verdade…" e "X mudou, agora é Y" trocam o
fato antigo; nada que veio de addon é apagado por aqui.
"""

from __future__ import annotations

import pytest

from aprendiz.capacidades import memoria_chat


@pytest.fixture
def base(assistente):
    assistente.ensinar("A senha do wifi é girassol42.", pergunta="senha do wifi")
    assistente.ensinar("A senha do wifi da casa da praia é mar2026.", pergunta="senha do wifi da praia")
    assistente.ensinar("A farmácia abre às 8h.", pergunta="horário da farmácia")
    return assistente


def _conversa(a, *frases):
    cid, ultima = None, None
    for f in frases:
        r = a.responder(f, conversa_id=cid, busca="bm25")
        cid, ultima = r["conversa_id"], r["mensagem"]
    return ultima


def _conteudos(a):
    return {c["conteudo"] for c in a.banco.listar_conhecimentos()}


# ---------------------------------------------------------------- leitura das frases
@pytest.mark.parametrize("frase, assunto", [
    ("esquece a senha do wifi", "a senha do wifi"),
    ("Esqueça o que eu te ensinei sobre a farmácia", "a farmacia"),
    ("apaga tudo sobre o carro", "o carro"),
    ("por favor remova a nota do dentista", "dentista"),
    ("esquece isso", memoria_chat.ULTIMO),
])
def test_le_pedido_de_esquecer(frase, assunto):
    assert memoria_chat.pedido_esquecer(frase)[0] == assunto


@pytest.mark.parametrize("frase", ["você esquece as coisas?", "esquece", "esquece tudo",
                                   "qual a senha do wifi", "excluir o pedido número 5",
                                   "como apagar registros de uma tabela"])
def test_nao_e_pedido_de_esquecer(frase):
    assert memoria_chat.pedido_esquecer(frase) is None


@pytest.mark.parametrize("texto, total, esperado", [
    ("sim", 1, "todos"), ("todos", 3, "todos"), ("1 e 3", 3, [0, 2]), ("o 2", 2, [1]),
    ("não", 2, "nao"), ("sim", 2, None), ("5", 2, None), ("qual a senha?", 2, None),
])
def test_le_escolha(texto, total, esperado):
    assert memoria_chat.ler_escolha(texto, total) == esperado


# ---------------------------------------------------------------- esquecer
def test_pede_confirmacao_e_so_apaga_depois(base):
    m = _conversa(base, "esquece o horário da farmácia")
    assert m["meta"]["tipo"] == "esquecer" and "Confirma?" in m["texto"]
    assert "A farmácia abre às 8h." in _conteudos(base)          # ainda não apagou
    m = _conversa(base, "esquece o horário da farmácia", "sim")
    assert "Esqueci" in m["texto"]
    assert "A farmácia abre às 8h." not in _conteudos(base)


def test_varios_achados_escolhe_pelo_numero(base):
    m = _conversa(base, "esquece a senha do wifi")
    assert "1." in m["texto"] and "2." in m["texto"]
    assert m["texto"].index("girassol42") < m["texto"].index("mar2026")   # a pergunta igual vem primeiro
    _conversa(base, "esquece a senha do wifi", "1")
    assert _conteudos(base) >= {"A senha do wifi da casa da praia é mar2026."}
    assert "A senha do wifi é girassol42." not in _conteudos(base)


def test_nao_cancela(base):
    m = _conversa(base, "esquece o horário da farmácia", "não")
    assert "não apaguei" in m["texto"] and "A farmácia abre às 8h." in _conteudos(base)


def test_mudar_de_assunto_abandona_o_pedido(base):
    m = _conversa(base, "esquece o horário da farmácia", "qual o horário da farmácia?")
    assert m["meta"]["tipo"] == "conhecimento" and "8h" in m["texto"]
    assert "A farmácia abre às 8h." in _conteudos(base)


def test_esquece_isso_apaga_o_ultimo_ensino(base):
    r = base.responder("aprenda que o dentista é na terça", busca="bm25")
    cid = r["conversa_id"]
    m = base.responder("esquece isso", conversa_id=cid, busca="bm25")["mensagem"]
    assert "Confirma?" in m["texto"] and "terça" in m["texto"]
    base.responder("sim", conversa_id=cid, busca="bm25")
    assert not any("terça" in t for t in _conteudos(base))


def test_assunto_desconhecido(base):
    m = _conversa(base, "esquece a placa do carro")
    assert "Não encontrei" in m["texto"]


def test_nao_apaga_o_que_veio_de_addon(base):
    base.banco.salvar_conhecimento("O SQL consulta tabelas.", tipo="pergunta", pergunta="o que é sql",
                                   texto_busca="sql consult tabel", addon_id="sql-basico")
    m = _conversa(base, "esquece o que é sql")
    assert "addon" in m["texto"] and "meta" in m and not (m["meta"].get("memoria"))


# ---------------------------------------------------------------- corrigir
@pytest.mark.parametrize("frase", [
    "a senha do wifi mudou, agora é casa456",
    "na verdade a senha do wifi é casa456",
    "Corrigindo: a senha do wifi é casa456",
    "a partir de agora a senha do wifi é casa456",   # sem o addon de compreensão (2.20)
])
def test_corrige_o_fato(base, frase):
    m = _conversa(base, frase)
    assert m["meta"]["tipo"] == "ensino" and "Antes era" in m["texto"]
    assert "A senha do wifi é casa456." in _conteudos(base)
    assert "A senha do wifi é girassol42." not in _conteudos(base)
    assert "A senha do wifi da casa da praia é mar2026." in _conteudos(base)   # o outro fica


def test_na_verdade_sem_fato_antigo_nao_vira_ensino(base):
    m = _conversa(base, "na verdade eu queria saber qual é o horário da farmácia")
    assert m["meta"]["tipo"] != "ensino"


def test_mudou_sem_fato_antigo_aprende_como_novo(base):
    m = _conversa(base, "o horário do mercado mudou para 9h")
    assert m["meta"]["tipo"] == "ensino" and "aprendi como novo" in m["texto"]


def test_mudou_sem_valor_nao_e_ensino():
    assert memoria_chat.frase_mudou("meu chefe mudou de setor") is None


# ---------------------------------------------------------------- dúvidas não viram pedido (homologação)
def test_apaga_sem_nada_do_dono_segue_como_pergunta(base):
    base.banco.salvar_conhecimento("Use DELETE FROM tabela WHERE ...", tipo="pergunta",
                                   pergunta="como apagar dados em sql",
                                   texto_busca="apag dad sql delet tabel", addon_id="sql-basico")
    for frase in ("exclua o pedido número 5", "apague os registros duplicados"):
        assert _conversa(base, frase)["meta"]["tipo"] != "esquecer"


def test_esquece_e_sempre_pedido(base):
    assert "Não encontrei" in _conversa(base, "esquece a placa do carro")["texto"]
    assert memoria_chat.pedido_esquecer("apaga o que eu te ensinei sobre o carro") == ("o carro", True)
    assert memoria_chat.pedido_esquecer("apaga a senha do wifi") == ("a senha do wifi", False)
