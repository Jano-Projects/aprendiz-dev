"""Uma só instância do Aprendiz (2.18): o segundo "aprendiz" pede a janela ao que já está aberto."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from aprendiz.api import criar_app
from aprendiz.aplicativo import desktop


@pytest.fixture
def app(tmp_path):
    return criar_app(tmp_path / "api.db")


def test_abrir_janela_exige_a_senha_da_instancia(app):
    pedidos = []
    app.state.token_instancia = "senha"
    app.state.abrir_janela = pedidos.append
    with TestClient(app) as c:
        assert c.post("/api/instancia/abrir", json={"ferramenta": "jasperlivre"}).status_code == 403
        assert c.post("/api/instancia/abrir", json={"ferramenta": "jasperlivre"},
                      headers={"X-Aprendiz-Token": "outra"}).status_code == 403
        assert c.post("/api/instancia/abrir", json={"ferramenta": "../x"},
                      headers={"X-Aprendiz-Token": "senha"}).status_code == 400
        r = c.post("/api/instancia/abrir", json={"ferramenta": "jasperlivre"}, headers={"X-Aprendiz-Token": "senha"})
        assert r.status_code == 200
    for _ in range(50):
        if pedidos:
            break
        time.sleep(0.02)
    assert pedidos == ["jasperlivre"]


def test_sem_senha_definida_ninguem_abre(app):
    with TestClient(app) as c:
        assert c.post("/api/instancia/abrir", json={}, headers={"X-Aprendiz-Token": ""}).status_code == 403


class _Instancia(BaseHTTPRequestHandler):
    recebidos: list = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ok = self.headers.get("X-Aprendiz-Token") == "senha"
        if ok:
            _Instancia.recebidos.append(corpo)
        self.send_response(200 if ok else 403)
        self.send_header("Content-Length", "0")
        self.end_headers()


@pytest.fixture
def dados(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop.config, "pasta_dados", lambda: tmp_path)
    return tmp_path


def test_entrega_a_janela_a_instancia_aberta(dados):
    servidor = HTTPServer(("127.0.0.1", 0), _Instancia)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        assert desktop.entregar_a_instancia_aberta("calculadora-rtc") is False     # sem arquivo
        desktop.gravar_instancia(servidor.server_address[1], "senha")
        assert desktop.entregar_a_instancia_aberta("calculadora-rtc") is True
        assert _Instancia.recebidos[-1] == {"ferramenta": "calculadora-rtc"}
        if os.name == "posix":
            assert (dados / "instancia.json").stat().st_mode & 0o777 == 0o600
    finally:
        servidor.shutdown()


def test_instancia_que_caiu_nao_segura_a_abertura(dados):
    desktop.gravar_instancia(1, "senha")          # porta 1: ninguém responde
    assert desktop.entregar_a_instancia_aberta(None) is False


def test_apaga_so_o_arquivo_desta_instancia(dados):
    desktop.gravar_instancia(5000, "senha")
    desktop.apagar_instancia()
    assert not (dados / "instancia.json").exists()
    (dados / "instancia.json").write_text(json.dumps({"porta": 5000, "token": "x", "pid": -1}))
    desktop.apagar_instancia()
    assert (dados / "instancia.json").exists()


class _JanelaFalsa:
    def __init__(self, nome):
        self.nome, self.restaurada = nome, 0

    def restore(self):
        self.restaurada += 1

    def show(self):
        pass


class _WebviewFalso:
    def __init__(self):
        self.criadas = []

    def create_window(self, titulo, url, **kw):
        self.criadas.append(url)
        return _JanelaFalsa(url)


def test_janela_da_mesma_ferramenta_volta_a_frente():
    webview = _WebviewFalso()
    janelas = desktop.JanelasNativas(webview)
    janelas.criar(None, "principal", (1, 1))
    janelas.abrir("calculadora-rtc", "calc", (1, 1))
    janelas.abrir("calculadora-rtc", "calc", (1, 1))
    janelas.abrir("jasperlivre", "jl", (1, 1))
    assert webview.criadas == ["principal", "calc", "jl"]
    assert janelas.janelas["calculadora-rtc"].restaurada == 1
