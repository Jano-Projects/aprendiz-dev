"""
Cópia completa (2.21): exportar o Aprendiz inteiro e restaurar em outro
aparelho, com tudo: conhecimento, cofre (ainda cifrado), conversas, addons e
configurações. Restaurar guarda antes uma cópia do que havia.
"""

from __future__ import annotations

import base64
import io
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aprendiz.api import criar_app
from aprendiz.memoria import copia_completa
from aprendiz.memoria.banco import VERSAO_ESQUEMA
from aprendiz.memoria.copia_completa import ErroCopia

SENHA_COFRE = "minha senha forte"


def _envio(dados: bytes, **extra) -> dict:
    return {"nome_arquivo": "aprendiz.aprendiz-backup",
            "conteudo_base64": base64.b64encode(dados).decode(), **extra}


@pytest.fixture
def origem(tmp_path):
    """O aparelho antigo: um fato, um segredo no cofre e uma conversa."""
    with TestClient(criar_app(tmp_path / "origem.db")) as c:
        c.post("/api/chat", json={"mensagem": "aprenda que a farmácia abre às 8h"})
        c.post("/api/cofre/criar", json={"senha": SENHA_COFRE})
        c.post("/api/chat", json={"mensagem": "aprenda em segredo que a senha do banco é pinguim7781"})
        yield c


@pytest.fixture
def destino(tmp_path):
    """O aparelho novo, já com algo seu (que a restauração substitui)."""
    with TestClient(criar_app(tmp_path / "destino.db")) as c:
        c.post("/api/conhecimentos", json={"pergunta": "coisa do aparelho novo", "conteudo": "some"})
        yield c



def test_leva_tudo_para_o_outro_aparelho(origem, destino, tmp_path):
    dados = origem.post("/api/copia/exportar", json={}).content
    previa = destino.post("/api/copia/inspecionar", json=_envio(dados)).json()
    assert previa["manifesto"]["contagens"]["conhecimentos"] == 2
    assert previa["manifesto"]["contagens"]["no_cofre"] == 1
    assert previa["manifesto"]["contagens"]["conversas"] >= 1
    assert previa["atual"]["conhecimentos"] == 1

    assert destino.post("/api/copia/restaurar", json=_envio(dados)).status_code == 400   # sem confirmar
    r = destino.post("/api/copia/restaurar", json=_envio(dados, confirmacao="RESTAURAR")).json()
    assert Path(r["backup"]).exists()                                   # o que havia foi guardado

    perguntas = {c["pergunta"] for c in destino.get("/api/conhecimentos").json()["itens"]}
    assert "coisa do aparelho novo" not in perguntas and "a farmácia" in perguntas
    assert destino.get("/api/conversas").json()
    # O cofre veio cifrado e fechado: abre com a mesma senha.
    assert destino.get("/api/cofre").json() == {"existe": True, "aberto": False, "minutos": 5}
    assert destino.post("/api/cofre/abrir", json={"senha": SENHA_COFRE}).status_code == 200
    itens = destino.get("/api/conhecimentos?filtro=senha").json()["itens"]
    assert [i["conteudo"] for i in itens if i["protegido"]] == ["A senha do banco é pinguim7781."]


def test_sem_senha_o_segredo_continua_cifrado_no_arquivo(origem):
    dados = origem.post("/api/copia/exportar", json={}).content
    banco = zipfile.ZipFile(io.BytesIO(dados)).read("aprendiz.db")
    assert b"farm" in banco                     # o resto é legível sem senha
    assert b"pinguim7781" not in banco          # o cofre, não


def test_copia_com_senha(origem, destino):
    dados = origem.post("/api/copia/exportar", json={"senha": "senha da copia"}).content
    assert copia_completa.cifrado(dados) and b"farm" not in dados
    assert "protegida" in destino.post("/api/copia/inspecionar", json=_envio(dados)).json()["detail"]
    assert "incorreta" in destino.post("/api/copia/inspecionar",
                                       json=_envio(dados, senha="outra senha")).json()["detail"]
    ok = destino.post("/api/copia/inspecionar", json=_envio(dados, senha="senha da copia")).json()
    assert ok["manifesto"]["cifrado"] is True
    assert origem.post("/api/copia/exportar", json={"senha": "123"}).status_code == 400


def test_recusa_arquivo_que_nao_e_copia(destino):
    assert destino.post("/api/copia/inspecionar", json=_envio(b"qualquer coisa")).status_code == 400
    assert destino.post("/api/copia/inspecionar",
                        json={**_envio(b"x"), "nome_arquivo": "foto.png"}).status_code == 400


def test_recusa_copia_de_versao_mais_nova(origem, tmp_path):
    dados = origem.post("/api/copia/exportar", json={}).content
    z = zipfile.ZipFile(io.BytesIO(dados))
    banco = tmp_path / "novo.db"
    banco.write_bytes(z.read("aprendiz.db"))
    con = sqlite3.connect(banco)
    con.execute("UPDATE meta SET valor = ? WHERE chave = 'versao_esquema'", (str(VERSAO_ESQUEMA + 1),))
    con.commit()
    con.close()
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as novo:
        novo.writestr("manifesto.json", z.read("manifesto.json"))
        novo.write(banco, "aprendiz.db")
    with pytest.raises(ErroCopia, match="mais novo"):
        copia_completa.ler(saida.getvalue(), None, VERSAO_ESQUEMA)


def test_assistente_reconhece_o_banco_restaurado(origem, destino):
    dados = origem.post("/api/copia/exportar", json={}).content
    destino.post("/api/copia/restaurar", json=_envio(dados, confirmacao="RESTAURAR"))
    assistente = destino.app.state.assistente
    r = assistente.responder("que horas abre a farmácia?", busca="bm25")
    assert "8h" in r["mensagem"]["texto"]
    assert not assistente.cofre.aberto
