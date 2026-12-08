"""
Cofre (2.20): itens sensíveis cifrados com a senha do dono. O segredo não
fica em texto puro em lugar nenhum do banco (conhecimento, índice, histórico,
meta do Monitor, título da conversa) e só aparece com o cofre aberto.
"""

from __future__ import annotations

import sqlite3

import pytest

from aprendiz.addons import exportacao
from aprendiz.capacidades import memoria_chat
from aprendiz.memoria import cofre as modulo_cofre
from aprendiz.memoria.cofre import Cofre, ErroCofre, protegido

SEGREDO = "pinguim7781"


def _tudo_do_banco(banco) -> str:
    """O arquivo inteiro como texto: nenhum segredo pode aparecer aqui."""
    con = sqlite3.connect(banco.caminho)
    partes = []
    for (tabela,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        partes += [repr(l) for l in con.execute(f'SELECT * FROM "{tabela}"')]
    con.close()
    return "\n".join(partes)


def _conversa(a, *frases):
    cid, ultima = None, None
    for f in frases:
        r = a.responder(f, conversa_id=cid, busca="bm25")
        cid, ultima = r["conversa_id"], r["mensagem"]
    return ultima


@pytest.fixture
def com_cofre(assistente):
    assistente.cofre.criar("minha senha forte")
    return assistente


# ---------------------------------------------------------------- o cofre em si
def test_cifra_e_decifra(com_cofre):
    c = com_cofre.cofre
    cifrado = c.cifrar("segredo")
    assert protegido(cifrado) and "segredo" not in cifrado
    assert c.decifrar(cifrado) == "segredo"
    assert c.cifrar("segredo") != cifrado             # nonce novo a cada vez


def test_senha_errada_nao_abre(com_cofre):
    com_cofre.cofre.fechar()
    with pytest.raises(ErroCofre, match="incorreta"):
        com_cofre.cofre.abrir("outra senha")
    com_cofre.cofre.abrir("minha senha forte")
    assert com_cofre.cofre.aberto


def test_senha_curta_nao_cria(assistente):
    with pytest.raises(ErroCofre, match="pelo menos"):
        assistente.cofre.criar("123")


def test_fecha_sozinho_sem_uso(assistente):
    agora = [0.0]
    cofre = Cofre(assistente.banco, relogio=lambda: agora[0])
    cofre.criar("minha senha forte")
    agora[0] += modulo_cofre.MINUTOS_ABERTO * 60 - 1
    assert cofre.aberto
    cofre.cifrar("x")                                 # usar adia o fechamento
    agora[0] += modulo_cofre.MINUTOS_ABERTO * 60 + 1
    assert not cofre.aberto
    with pytest.raises(ErroCofre):
        cofre.cifrar("x")


def test_conteudo_mexido_nao_abre(com_cofre):
    cifrado = com_cofre.cofre.cifrar("segredo")
    mexido = cifrado[:-4] + ("AAAA" if not cifrado.endswith("AAAA") else "BBBB")
    with pytest.raises(ErroCofre, match="corrompido"):
        com_cofre.cofre.decifrar(mexido)


# ---------------------------------------------------------------- frases
@pytest.mark.parametrize("frase, esperado", [
    ("aprenda em segredo que a senha do banco é 1", "aprenda que a senha do banco é 1"),
    ("segredo: o pin é 1", "anote que o pin é 1"),
    ("guarde no cofre que a senha é 1", "guarde que a senha é 1"),
    ("aprenda que o segredo do bolo é amor", None),
])
def test_marca_de_segredo(frase, esperado):
    assert memoria_chat.tirar_marca_segredo(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("proteja isso", ("proteger", memoria_chat.ULTIMO)),
    ("coloca a senha do banco no cofre", ("proteger", "a senha do banco")),
    ("tira a senha do wifi do cofre", ("desproteger", "a senha do wifi")),
    ("abre o cofre", ("abrir", None)),
    ("fecha o cofre", ("fechar", None)),
    ("o que é um cofre?", None),
])
def test_pedidos_do_cofre(frase, esperado):
    assert memoria_chat.pedido_cofre(frase) == esperado


# ---------------------------------------------------------------- pelo chat
def test_ensino_em_segredo_fica_cifrado_em_todo_lugar(com_cofre):
    m = _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    assert m["meta"]["tipo"] == "ensino" and "cofre" in m["texto"]
    r = _conversa(com_cofre, "qual a senha do banco?")
    assert SEGREDO in r["texto"]                      # ao vivo, com o cofre aberto
    assert SEGREDO not in _tudo_do_banco(com_cofre.banco)   # gravado: nunca


def test_com_cofre_fechado_nao_mostra(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    com_cofre.cofre.fechar()
    r = _conversa(com_cofre, "qual a senha do banco?")
    assert SEGREDO not in r["texto"] and "protegido" in r["texto"]
    assert r["meta"]["cofre"] == {"acao": "abrir", "repetir": True}


def test_o_segredo_nao_entra_no_indice(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    assert _conversa(com_cofre, SEGREDO)["meta"]["tipo"] != "conhecimento"


def test_sem_cofre_nada_e_gravado(assistente):
    m = _conversa(assistente, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    assert m["meta"]["tipo"] == "cofre" and m["meta"]["cofre"]["acao"] == "criar"
    assert not assistente.banco.listar_conhecimentos()
    assert SEGREDO not in _tudo_do_banco(assistente.banco)   # nem a mensagem digitada


def test_proteja_isso_e_tira_do_cofre(com_cofre):
    r = com_cofre.responder(f"aprenda que a senha do portão é {SEGREDO}", busca="bm25")
    assert "proteja isso" in r["mensagem"]["texto"]   # parece sensível: sugere o cofre
    m = com_cofre.responder("proteja isso", conversa_id=r["conversa_id"], busca="bm25")["mensagem"]
    assert "Guardei no cofre" in m["texto"]
    assert all(protegido(c["conteudo"]) for c in com_cofre.banco.listar_conhecimentos())
    _conversa(com_cofre, "tira a senha do portão do cofre")
    assert not any(protegido(c["conteudo"]) for c in com_cofre.banco.listar_conhecimentos())


def test_mudou_mantem_no_cofre(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    m = _conversa(com_cofre, "a senha do banco mudou, agora é tucano5520")
    assert "Atualizei" in m["texto"]
    assert "tucano5520" not in _tudo_do_banco(com_cofre.banco)
    assert "tucano5520" in _conversa(com_cofre, "qual a senha do banco?")["texto"]


def test_esquecer_lista_sem_revelar(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    com_cofre.cofre.fechar()
    m = _conversa(com_cofre, "esquece a senha do banco")
    assert SEGREDO not in m["texto"] and "🔒" in m["texto"] and "Confirma?" in m["texto"]


def test_exportacao_deixa_o_cofre_de_fora(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    _conversa(com_cofre, "aprenda que a farmácia abre às 8h")
    itens = exportacao.previa(com_cofre.banco, recomendar=False)["conhecimentos"]
    assert [i["pergunta"] for i in itens] == ["a farmácia"]


def test_redefinir_apaga_so_o_cofre(com_cofre):
    _conversa(com_cofre, f"aprenda em segredo que a senha do banco é {SEGREDO}")
    _conversa(com_cofre, "aprenda que a farmácia abre às 8h")
    assert com_cofre.cofre.redefinir() == 1
    assert not com_cofre.cofre.existe
    assert [c["pergunta"] for c in com_cofre.banco.listar_conhecimentos()] == ["a farmácia"]


# ---------------------------------------------------------------- API (janela do cofre e Base de conhecimento)
def test_api_do_cofre(tmp_path):
    from fastapi.testclient import TestClient

    from aprendiz.api import criar_app
    with TestClient(criar_app(tmp_path / "api.db")) as c:
        assert c.get("/api/cofre").json()["existe"] is False
        assert c.post("/api/cofre/criar", json={"senha": "123"}).status_code == 400
        assert c.post("/api/cofre/criar", json={"senha": "minha senha forte"}).json()["aberto"] is True
        k = c.post("/api/conhecimentos", json={"pergunta": "pin do cartão", "conteudo": SEGREDO}).json()
        assert c.post(f"/api/conhecimentos/{k['id']}/proteger", json={"proteger": True}).json()["protegido"]
        item = c.get("/api/conhecimentos").json()["itens"][0]
        assert item["conteudo"] == SEGREDO                       # cofre aberto: a tela mostra
        c.post("/api/cofre/fechar")
        item = c.get("/api/conhecimentos").json()["itens"][0]
        assert SEGREDO not in item["conteudo"] and item["protegido"]
        assert c.put(f"/api/conhecimentos/{k['id']}", json={"pergunta": "pin do cartão",
                                                             "conteudo": "x"}).status_code == 423
        assert c.post("/api/cofre/abrir", json={"senha": "errada"}).status_code == 403
        assert c.post("/api/cofre/abrir", json={"senha": "minha senha forte"}).json()["aberto"]
        assert c.post("/api/cofre/redefinir", json={"confirmacao": "sim"}).status_code == 400
        assert c.post("/api/cofre/redefinir", json={"confirmacao": "APAGAR"}).json()["apagados"] == 1
