"""
Inicializador do app de desktop.

O Aprendiz é um servidor web local + uma interface HTML. Este módulo:

    1. sobe o servidor numa thread, em 127.0.0.1 (só este computador acessa);
    2. abre a interface como uma JANELA, tentando nesta ordem:

       a) janela nativa (pywebview), se estiver instalada:
          no Windows usa o Edge WebView2, que já vem com o sistema;
       b) "modo aplicativo" de um navegador Chromium (Chrome, Chromium, Edge,
          Brave): uma janela sem barra de endereço, parecida com um app.
          Usamos um perfil separado, então fechar a janela encerra o Aprendiz;
       c) o navegador padrão, numa aba comum (sempre funciona).

    3. encerra sozinho quando a interface é fechada. A página envia um
       "sinal de vida" a cada 10 s (POST /api/sinal); se os sinais param por
       90 s, o servidor sai. Isso evita processos esquecidos em segundo plano,
       principalmente no Windows, onde o executável não tem console.

Uso:
    python -m aprendiz                      # escolhe o melhor modo sozinho
    python -m aprendiz --modo navegador     # força abrir no navegador padrão
    python -m aprendiz --modo servidor      # só o servidor (acesse pelo navegador)
    python -m aprendiz --porta 9000
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from aprendiz.aplicativo import config
from aprendiz.api import criar_app
from aprendiz.capacidades.ponte import (comando_de_abertura, registrar_assistente, registrar_no_sistema,
                                       remover_do_sistema)

NAVEGADORES_CHROMIUM = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "microsoft-edge", "microsoft-edge-stable", "msedge", "brave-browser", "brave",
]

CAMINHOS_WINDOWS = [
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
]

CAMINHOS_MAC = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


TEMPO_SEM_SINAL = 90       # segundos sem sinal da interface até encerrar
TEMPO_HANDOFF = 5          # janela "fechou" rápido demais? o navegador repassou o pedido


def preparar_saidas() -> None:
    """
    No executável do Windows gerado com --windowed não há console:
    sys.stdout e sys.stderr valem None, e qualquer biblioteca que tente
    escrever neles (o uvicorn, por exemplo) quebra. Apontamos para o "nada".
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def log(mensagem: str) -> None:
    """print() seguro: no executável sem console, sys.stdout pode ser None."""
    if sys.stdout:
        print(f"[Aprendiz] {mensagem}", flush=True)


def escolher_porta(preferida: int) -> int:
    """Usa a porta preferida se estiver livre; senão, pede uma ao sistema."""
    for porta in (preferida, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            # Mesma opção que o uvicorn usa: sem ela, conexões recém-fechadas
            # (estado TIME_WAIT) fariam a porta parecer ocupada no Linux/macOS.
            # No Windows a opção tem outro significado, então não a usamos lá.
            if not sys.platform.startswith("win"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", porta))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("Nenhuma porta livre encontrada.")


def iniciar_servidor(porta: int):
    """Sobe o uvicorn numa thread e espera ele ficar pronto. Devolve (servidor, app)."""
    app = criar_app()
    cfg = uvicorn.Config(app, host="127.0.0.1", port=porta,
                         log_level="warning", access_log=False)
    servidor = uvicorn.Server(cfg)
    threading.Thread(target=servidor.run, daemon=True).start()

    limite = time.time() + 20
    while not servidor.started:
        if time.time() > limite:
            raise RuntimeError("O servidor demorou demais para iniciar.")
        time.sleep(0.05)
    return servidor, app


# ------------------------------------------------------------------ modos de janela
class JanelasNativas:
    """
    As janelas pywebview desta instância, por ferramenta (None = a janela principal). Uma ferramenta que pede o
    Aprendiz de novo traz a janela dela à frente; uma ferramenta nova ganha uma janela própria (2.18). O processo
    só termina quando a última janela fecha, então fechar a principal não derruba a da calculadora.
    """

    def __init__(self, webview) -> None:
        self.webview = webview
        self.janelas: dict[str | None, object] = {}
        self.trava = threading.Lock()

    def criar(self, ferramenta: str | None, url: str, tamanho: tuple[int, int]):
        janela = self.webview.create_window(config.NOME_APP, url, width=tamanho[0], height=tamanho[1],
                                            min_size=(380, 500))
        with self.trava:
            self.janelas[ferramenta] = janela
        try:
            janela.events.closed += lambda: self.janelas.pop(ferramenta, None)
        except AttributeError:      # pywebview antigo, sem eventos: a janela fica no dicionário
            pass
        return janela

    def abrir(self, ferramenta: str | None, url: str, tamanho: tuple[int, int]) -> None:
        with self.trava:
            existente = self.janelas.get(ferramenta)
        if existente is not None:
            try:
                existente.restore()
                existente.show()
                return
            except Exception:       # a janela já foi destruída: cria outra
                pass
        self.criar(ferramenta, url, tamanho)


def abrir_janela_nativa(url: str, tamanho: tuple[int, int] = (1120, 780), ferramenta: str | None = None,
                        ao_abrir=None) -> bool:
    """pywebview: bloqueia até a última janela ser fechada. False se não estiver disponível.
    `ao_abrir(janelas)` recebe o JanelasNativas, para a instância abrir mais janelas depois."""
    try:
        import webview  # type: ignore
    except ImportError:
        return False
    # Permite salvar arquivos gerados pela interface (ex.: exportar addon).
    # A opção existe a partir do pywebview 4.3; em versões antigas é ignorada.
    configuracoes = getattr(webview, "settings", None)
    if isinstance(configuracoes, dict):
        configuracoes["ALLOW_DOWNLOADS"] = True
    try:
        janelas = JanelasNativas(webview)
        janelas.criar(ferramenta, url, tamanho)
        if ao_abrir:
            ao_abrir(janelas)
        webview.start()
        return True
    except Exception as erro:  # sem backend gráfico, por exemplo
        log(f"Janela nativa indisponível ({erro}).")
        return False


# ------------------------------------------------------------------ uma só instância (2.18)
def arquivo_instancia() -> Path:
    return config.pasta_dados() / "instancia.json"


def entregar_a_instancia_aberta(ferramenta: str | None) -> bool:
    """
    Já há um Aprendiz aberto (mesmo usuário, mesma pasta de dados)? Pede a ele a janela (a da ferramenta, se
    houver) e devolve True: este processo não precisa subir um segundo servidor. False se não houver
    instância respondendo (o arquivo pode ter ficado de uma que caiu).
    """
    try:
        dados = json.loads(arquivo_instancia().read_text(encoding="utf-8"))
        porta, token = int(dados["porta"]), str(dados["token"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    pedido = urllib.request.Request(
        f"http://127.0.0.1:{porta}/api/instancia/abrir", method="POST",
        data=json.dumps({"ferramenta": ferramenta}).encode(),
        headers={"Content-Type": "application/json", "X-Aprendiz-Token": token})
    abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open   # 127.0.0.1: nunca por proxy
    try:
        with abrir(pedido, timeout=5) as resposta:
            return resposta.status == 200
    except OSError:
        return False


def gravar_instancia(porta: int, token: str) -> None:
    """Porta e senha desta instância, num arquivo que só o dono lê (como o da Ponte Jano)."""
    caminho = arquivo_instancia()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    fd = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"porta": porta, "token": token, "pid": os.getpid()}, f)
    os.replace(temporario, caminho)


def apagar_instancia() -> None:
    """Apaga o arquivo da instância, se ainda for o deste processo."""
    try:
        if json.loads(arquivo_instancia().read_text(encoding="utf-8")).get("pid") == os.getpid():
            arquivo_instancia().unlink()
    except (OSError, ValueError):
        pass


def encontrar_chromium() -> str | None:
    for nome in NAVEGADORES_CHROMIUM:
        caminho = shutil.which(nome)
        if caminho:
            return caminho
    candidatos = CAMINHOS_WINDOWS if sys.platform.startswith("win") else (
        CAMINHOS_MAC if sys.platform == "darwin" else [])
    for c in candidatos:
        caminho = os.path.expandvars(c)
        if Path(caminho).exists():
            return caminho
    return None


def abrir_modo_app(url: str, tamanho: tuple[int, int] = (1120, 780)) -> bool | None:
    """
    Janela de navegador Chromium sem barras. Bloqueia até ser fechada.
    Retorna False (nenhum Chromium), True (janela fechada pelo usuário) ou
    None (o navegador repassou a janela a um processo já aberto).
    """
    exe = encontrar_chromium()
    if not exe:
        return False
    perfil = config.pasta_dados() / "perfil-janela"
    try:
        processo = subprocess.Popen(
            [exe, f"--app={url}", f"--user-data-dir={perfil}",
             f"--window-size={tamanho[0]},{tamanho[1]}", "--no-first-run",
             "--no-default-browser-check"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError:
        return False
    log("Janela aberta. Feche a janela para encerrar o Aprendiz.")
    inicio = time.monotonic()
    processo.wait()
    # Se o navegador já estava aberto com esse perfil, o processo que lançamos
    # só repassa o pedido e termina na hora. Nesse caso, a janela continua
    # aberta e quem decide o encerramento é o sinal de vida.
    return time.monotonic() - inicio >= TEMPO_HANDOFF or None  # None = "repassou"


def esperar_ctrl_c() -> None:
    log("Pressione Ctrl+C para encerrar.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def esperar_interface(app) -> None:
    """
    Mantém o servidor vivo enquanto a interface estiver aberta.
    Sai com Ctrl+C ou quando os sinais de vida param por TEMPO_SEM_SINAL.
    """
    log("Feche a janela/aba (ou pressione Ctrl+C) para encerrar.")
    anterior = time.monotonic()
    try:
        while True:
            time.sleep(1)
            agora = time.monotonic()
            if agora - anterior > 10:
                # O computador provavelmente hibernou: não conta esse tempo.
                app.state.ultimo_sinal = agora if app.state.ultimo_sinal else None
            anterior = agora
            ultimo = app.state.ultimo_sinal
            if ultimo is not None and agora - ultimo > TEMPO_SEM_SINAL:
                log("Interface fechada.")
                return
    except KeyboardInterrupt:
        pass


def id_de_ferramenta(valor: str) -> str:
    """Valida o --ferramenta: o mesmo formato de id dos manifestos (docs/referencia/ponte.md)."""
    if not re.fullmatch(r"[a-z0-9-]{1,64}", valor):
        raise argparse.ArgumentTypeError("use só minúsculas, números e hífen (ex.: calculadora-rtc)")
    return valor


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="aprendiz", description="Assistente pessoal local.")
    parser.add_argument("--porta", type=int, default=config.PORTA_PADRAO)
    parser.add_argument("--modo", choices=["auto", "janela", "app", "navegador", "servidor"],
                        default="auto", help="como abrir a interface (padrão: auto)")
    parser.add_argument("--ferramenta", type=id_de_ferramenta, metavar="ID",
                        help="abre em modo ferramenta, como painel de ajuda da ferramenta ID")
    # Usadas pelos instaladores (com administrador): avisam a máquina inteira que o Aprendiz existe.
    parser.add_argument("--registrar-ponte", action="store_true",
                        help="grava o manifesto da Ponte Jano no nível da máquina e sai")
    parser.add_argument("--remover-ponte", action="store_true",
                        help="tira o manifesto da Ponte Jano do nível da máquina e sai")
    args = parser.parse_args(argv)
    if args.registrar_ponte or args.remover_ponte:
        if args.registrar_ponte:
            registrar_no_sistema(config.VERSAO)
        else:
            remover_do_sistema()
        return

    preparar_saidas()
    # Uma só instância (2.18): com o Aprendiz já aberto, a janela pedida (o botão de uma ferramenta, o menu)
    # abre nele, e este processo termina. Dois Aprendizes ao mesmo tempo dividiriam o mesmo banco.
    if args.modo != "servidor" and entregar_a_instancia_aberta(args.ferramenta):
        log("O Aprendiz já estava aberto: a janela abriu nele.")
        return
    porta = escolher_porta(args.porta)
    servidor, app = iniciar_servidor(porta)
    url = f"http://127.0.0.1:{porta}/"
    token = secrets.token_urlsafe(24)
    app.state.token_instancia = token
    gravar_instancia(porta, token)
    log(f"Servidor em {url}  ·  dados em {config.pasta_dados()}")
    # Ponte Jano: avisa às ferramentas que o Aprendiz está instalado (docs/referencia/ponte.md).
    executavel, argumentos, pasta_trabalho = comando_de_abertura()
    registrar_assistente(config.VERSAO, executavel, argumentos=argumentos, pasta_trabalho=pasta_trabalho)
    # Modo ferramenta: janela estreita (a interface entra no layout compacto)
    # e o chat manda o id da ferramenta em cada pergunta.
    tamanho = (1120, 780)
    if args.ferramenta:
        url += f"?ferramenta={args.ferramenta}"
        tamanho = (460, 760)

    base = f"http://127.0.0.1:{porta}/"

    def url_de(ferramenta: str | None) -> str:
        return base + (f"?ferramenta={ferramenta}" if ferramenta else "")

    def tamanho_de(ferramenta: str | None) -> tuple[int, int]:
        return (460, 760) if ferramenta else (1120, 780)

    # Como esta instância abre mais uma janela quando outro "aprendiz" é chamado: no navegador, por padrão;
    # a janela nativa e a do Chromium trocam isto abaixo.
    app.state.abrir_janela = lambda ferramenta: webbrowser.open(url_de(ferramenta))

    def com_janelas_nativas(janelas: JanelasNativas) -> None:
        app.state.abrir_janela = lambda ferramenta: janelas.abrir(ferramenta, url_de(ferramenta), tamanho_de(ferramenta))

    def com_chromium(ferramenta: str | None) -> None:
        # O Chromium já aberto com o mesmo perfil recebe a janela nova (o processo lançado só a repassa).
        exe = encontrar_chromium()
        if not exe:
            webbrowser.open(url_de(ferramenta))
            return
        largura, altura = tamanho_de(ferramenta)
        subprocess.Popen([exe, f"--app={url_de(ferramenta)}", f"--user-data-dir={config.pasta_dados() / 'perfil-janela'}",
                          f"--window-size={largura},{altura}", "--no-first-run", "--no-default-browser-check"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        if args.modo == "servidor":
            esperar_ctrl_c()
        elif args.modo == "navegador":
            webbrowser.open(url)
            esperar_interface(app)
        elif args.modo == "janela":
            if not abrir_janela_nativa(url, tamanho, args.ferramenta, com_janelas_nativas):
                log("pywebview não instalado. Rode o instalador com --janela-nativa.")
        elif args.modo == "app":
            app.state.abrir_janela = com_chromium
            resultado = abrir_modo_app(url, tamanho)
            if resultado is False:
                log("Nenhum navegador Chromium encontrado.")
            elif resultado is None:
                esperar_interface(app)
        else:  # auto
            if abrir_janela_nativa(url, tamanho, args.ferramenta, com_janelas_nativas):
                pass
            else:
                app.state.abrir_janela = com_chromium
                resultado = abrir_modo_app(url, tamanho)
                if resultado is None:
                    esperar_interface(app)
                elif resultado is False:
                    webbrowser.open(url)
                    esperar_interface(app)
    except KeyboardInterrupt:   # Ctrl+C no terminal com a janela aberta: encerra sem traceback
        pass
    finally:
        apagar_instancia()
        servidor.should_exit = True
        log("Até logo!")


if __name__ == "__main__":
    main()
