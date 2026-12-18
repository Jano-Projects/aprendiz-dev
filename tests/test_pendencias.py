"""Perguntas sem resposta (2.25): o que é anotado, o que nunca é, e a exportação para o addon."""

import json

import pytest

from aprendiz.addons.pacote import criar_pacote
from aprendiz.capacidades.ponte import Ponte
from aprendiz.core import pendencias


def fragmento(ref, perguntas, conteudo):
    return {"pergunta": perguntas[0], "variacoes": perguntas[1:], "conteudo": conteudo, "tipo": "pergunta",
            "teia": {"ref": ref, "assuntos": [], "porques": []}}


ADDON = [fragmento("nota", ["o que muda na minha nota", "a nota destaca o imposto"], "A nota passa a destacar a CBS."),
         fragmento("rede", ["posso usar a ferramenta pela rede"], "Com o código de acesso, outros entram.")]
MANIFESTO = {"id": "aplicacao-ferramenta", "nome": "Ferramenta", "versao": "1.3.0", "autor": "Teste",
             "descricao": "Teste.", "licenca": "MIT", "origem": "terceiros"}


@pytest.fixture
def na_ferramenta(assistente, tmp_path):
    pasta = tmp_path / "ferramentas"
    pasta.mkdir()
    (pasta / "ferramenta.json").write_text(json.dumps({
        "ponte": 1, "papel": "ferramenta", "id": "ferramenta", "nome": "Ferramenta", "versao": "1.0.0",
        "addon_recomendado": "aplicacao-ferramenta", "acoes": []}), encoding="utf-8")
    assistente.instalar_addon(criar_pacote(MANIFESTO, ADDON))
    assistente.ponte = Ponte(pastas=[pasta], execucao=tmp_path)
    return lambda mensagem: assistente.responder(mensagem, None, ferramenta="ferramenta")["mensagem"]


def test_limpar_tira_numeros_e_emails():
    texto = pendencias.limpar("CNPJ 12.345.678/0001-90, chave 3526 1212 3456 7800 0190 5500 1000 0000 1910 "
                              "e e-mail fiscal@empresa.com.br, alíquota 10,4% em 2027")
    assert "12.345" not in texto and "fiscal@" not in texto and "3526" not in texto
    assert texto.count("[número]") == 2 and "[e-mail]" in texto and "10,4%" in texto and "2027" in texto


def test_anota_o_que_nao_soube_uma_vez_so(na_ferramenta, banco):
    msg = na_ferramenta("Como faço uma laje de 30 metros quadrados e quanto cimento vai?")
    assert msg["meta"]["tipo"] == "desconhecido" and msg["meta"]["pendencia"]
    na_ferramenta("como faço uma LAJE de 30 metros quadrados e quanto cimento vai")
    itens = banco.listar_pendencias()
    assert len(itens) == 1 and itens[0]["vezes"] == 2 and itens[0]["motivo"] == "nao_sabia"
    assert itens[0]["addon"] == "aplicacao-ferramenta" and itens[0]["versao_addon"] == "1.3.0"


def test_anota_so_a_parte_que_faltou(na_ferramenta, banco):
    msg = na_ferramenta("O que muda na minha nota e quem descobriu o Brasil?")
    assert "destacar a CBS" in msg["texto"]
    [item] = banco.listar_pendencias()
    assert item["motivo"] == "parte_sem_resposta" and item["texto"] == "quem descobriu o Brasil"
    assert "O que muda na minha nota" in item["detalhe"]


def test_resposta_certa_nao_e_anotada(na_ferramenta, banco):
    assert not na_ferramenta("o que muda na minha nota?")["meta"].get("pendencia")
    assert banco.listar_pendencias() == []


def test_nao_ajudou_e_anotado(na_ferramenta, assistente, banco):
    msg = na_ferramenta("o que muda na minha nota?")
    assistente.avaliar(msg["id"], util=False)
    [item] = banco.listar_pendencias()
    assert item["motivo"] == "nao_ajudou" and "o que muda na minha nota" in item["detalhe"]


def test_fora_da_ferramenta_nada_e_anotado(assistente, banco):
    assistente.responder("qual o nome do meu primeiro cachorro?")
    assert banco.listar_pendencias() == []


def test_desligado_nao_anota(na_ferramenta, assistente, banco):
    assistente.ligar_pendencias(False)
    na_ferramenta("Como faço uma laje de 30 metros quadrados?")
    assert banco.listar_pendencias() == [] and not assistente.anotar_pendencias
    assistente.ligar_pendencias(True)
    assert assistente.anotar_pendencias


def test_maximo_e_reset_de_conversas(banco):
    for i in range(12):
        banco.registrar_pendencia(f"f|p{i}", {"ferramenta": "f", "addon": "", "versao_addon": "", "motivo": "nao_sabia",
                                              "texto": f"p{i}", "detalhe": "", "versao_app": "x"}, 10)
    assert len(banco.listar_pendencias()) == 10
    banco.resetar(conhecimentos=False, linguagem=False, conversas=True, addons=False, configuracoes=False)
    assert banco.listar_pendencias() == []


def test_exportar_txt_e_csv(na_ferramenta, banco):
    na_ferramenta("Como faço uma laje de 30 metros quadrados?")
    na_ferramenta("O que muda na minha nota e quem descobriu o Brasil?")
    texto = pendencias.como_texto(banco.listar_pendencias(), "9.9.9")
    assert "# ==== ferramenta · addon aplicacao-ferramenta 1.3.0" in texto
    assert "P: Como faço uma laje de 30 metros quadrados?" in texto and "P: quem descobriu o Brasil" in texto
    csv = pendencias.como_csv(banco.listar_pendencias())
    assert csv.startswith("\ufeffferramenta;addon") and "parte sem resposta" in csv


def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from aprendiz.api.servidor import criar_app
    app = criar_app(tmp_path / "api.db")
    app.state.banco.registrar_pendencia("f|laje", {"ferramenta": "f", "addon": "", "versao_addon": "",
                                                   "motivo": "nao_sabia", "texto": "Como faço uma laje?",
                                                   "detalhe": "", "versao_app": "x"}, 10)
    with TestClient(app) as cliente:
        dados = cliente.get("/api/pendencias").json()
        assert dados["total"] == 1 and dados["ligado"] and dados["ferramentas"] == ["f"]
        arquivo = cliente.get("/api/pendencias/arquivo?formato=txt")
        assert arquivo.status_code == 200 and "P: Como faço uma laje?" in arquivo.text
        assert "attachment" in arquivo.headers["content-disposition"]
        assert cliente.get("/api/pendencias/arquivo?formato=pdf").status_code == 400
        assert cliente.post("/api/pendencias/registro", json={"ligado": False}).json() == {"ligado": False}
        assert cliente.delete(f"/api/pendencias/{dados['itens'][0]['id']}").json() == {"apagadas": 1}
        assert cliente.get("/api/pendencias/arquivo").status_code == 404


def test_ferramenta_conferir_le_o_arquivo_exportado(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ferramentas"))
    from conferir_pendencias import ler_arquivo
    arquivo = tmp_path / "p.txt"
    arquivo.write_text(pendencias.como_texto([{
        "ferramenta": "calculadora-rtc", "addon": "a", "versao_addon": "1", "motivo": "nao_sabia",
        "texto": "pergunta um", "detalhe": "", "vezes": 1, "criada_em": "2026-12-18T10:00:00+00:00",
        "ultima_em": "2026-12-18T10:00:00+00:00", "versao_app": "x"}], "x"), encoding="utf-8")
    assert ler_arquivo(arquivo) == [("calculadora-rtc", "pergunta um")]
