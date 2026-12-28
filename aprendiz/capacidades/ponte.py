"""
Ponte Jano: o Aprendiz chamando ações das ferramentas instaladas.

O contrato completo está em docs/referencia/ponte.md. Resumo do caminho de um pedido:

1. Descoberta: lê os manifestos `<id>.json` da pasta compartilhada (nível do
   sistema e do usuário; o do usuário prevalece).
2. Escolha da ação: compara a mensagem com as frases de `exemplos` de cada
   ação, sem os números e as datas ("quanto é 7 mais 8" ≈ "quanto é 2 mais 3").
3. Parâmetros: datas e números saem da própria mensagem, na ordem em que
   aparecem; o que faltar o Aprendiz pergunta, um de cada vez.
4. Chamada: lê o arquivo de execução privado (porta e token) e faz
   POST /ponte/acao em 127.0.0.1. A ferramenta executa e atualiza a própria tela.

A ponte só age no modo ferramenta (conversa aberta de dentro de uma
ferramenta): fora dele, o Aprendiz responde como sempre.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

from rapidfuzz import fuzz
from rapidfuzz.distance import OSA

from aprendiz.linguagem.normalizador import normalizar

VERSAO_PONTE = 1
LIMIAR_ACAO = 70        # semelhança mínima (0–100) entre a mensagem e um exemplo
TEMPO_LIMITE = 45       # segundos esperando a ferramenta executar (compilar um relatório grande ou
                        # o primeiro cálculo logo ao abrir a calculadora passam de 15 s)

_SIM = {"sim", "s", "pode", "confirmo", "confirma", "ok", "isso", "manda", "faz", "faca"}
_NAO = {"nao", "n", "cancela", "cancelar", "deixa", "esquece", "para", "pare"}
_NUMERICOS = {"inteiro", "decimal"}
LIMIAR_FRASE_DO_DONO = 85   # semelhança com uma frase ensinada para dispensar as `palavras` da ação

# Repetir ou corrigir o último pedido (2.14): "de novo", "agora para 01/01/2028", "e com o chocolate?".
# Só o começo da frase conta; o resto são os valores novos.
_REPETIR = re.compile(
    r"^(?:de novo|denovo|outra vez|mais uma vez|repete|repita|refaz|refaca|faz de novo|faca de novo)\b"
    r"|^(?:agora|na verdade|corrigindo|melhor|troca|troque|muda|mude|nao era|era)\b"
    r"|^e (?:com|para|pra|em|no|na|o|a|os|as|se|agora|de)\b")
_PURO_REPETIR = {"de novo", "denovo", "outra vez", "mais uma vez", "repete", "repita", "refaz", "refaca",
                 "faz de novo", "faca de novo", "repete o ultimo", "repete o ultimo pedido", "de novo por favor"}
# Onde uma frase com dois comandos se divide: "… e calcula a nota", "…, depois compila", "… e em seguida …".
_SEPARADOR = re.compile(r"\s*(?:,\s*|;\s*)?\b(?:e depois|e em seguida|e entao|e então|depois|em seguida|e)\b\s+"
                        r"|\s*[,;]\s+", re.IGNORECASE)
# "e se fosse...": hipótese, não pedido (o valor não está claro).
_HIPOTESE = re.compile(r"\b(?:fosse|fossem|seria|seriam|for)\b")
# Palavras de pergunta: "e o que é cst?" depois de um cálculo é dúvida, não repetição.
_PERGUNTA = re.compile(r"\b(?:o que|como|por que|porque|pq|quando|onde|quanto|qual|quais|quem)\b")

# Jeitos de perguntar o que dá para pedir à ferramenta (comparados com folga: "o q vc faz aqui?" vale)
_O_QUE_POSSO = (
    "o que posso pedir aqui", "o que voce faz aqui", "o que voce sabe fazer aqui", "o que voce consegue fazer",
    "quais comandos", "quais sao os comandos", "o que da para pedir", "o que da pra fazer aqui",
    "ajuda", "comandos", "me ajuda", "como te uso aqui",
)

# Palavras que sobram de um comando sem serem o valor de um parâmetro de texto:
# "qual a diferença de imposto *sobre o item* chocolate *de hoje*" → "chocolate".
_VAZIAS = {
    "tambem", "agora", "depois", "quero", "queria", "preciso", "gostaria", "poderia",
    "a", "o", "as", "os", "um", "uma", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "e", "entre", "para", "pra", "por", "pelo", "pela", "com", "sobre", "que", "qual", "quais", "se",
    "item", "produto", "mercadoria", "dia", "data", "favor", "aprendiz", "me", "mim", "eu", "voce",
    "hoje", "amanha", "ontem", "ai", "aqui", "agora", "isso", "esse", "essa", "este", "esta",
}

# Ações que só leem a tela (2.27). O manifesto diz com `"consulta": true`; numa ferramenta anterior a esse
# campo, vale o começo do nome da ação.
_NOME_DE_CONSULTA = re.compile(r"^(?:descrever|explicar|resumir|mostrar|listar|conferir)_")
# "o relatório está em paisagem ou retrato?", "tem grupo?": pergunta como a coisa ESTÁ, não pede para mudar.
_PERGUNTA_ESTADO = re.compile(
    r"^(?:(?:o|a|os|as|esse|essa|esses|essas|este|esta|meu|minha)\s+[\w-]+\s+(?:(?:do|da|de|desse|deste|aberto|aberta)\s+)?"
    r"(?:[\w-]+\s+)?)?(?:esta|estao|tem|sao|ficou|usa|usam|possui)\b")
# "o que é cbs?", "o que significa diverge?": pede o conceito, mesmo que a palavra também esteja na tela.
_CONCEITO = re.compile(r"^(?:e )?o que (?:e|sao|significa|significam|quer dizer)\b")
_VER = frozenset({"mostra", "mostre", "mostrar", "ver", "veja", "exibe", "exiba", "exibir", "lista", "liste", "listar"})
_MUDAR = frozenset({"troca", "troque", "trocar", "muda", "mude", "mudar", "altera", "altere", "alterar", "define", "defina",
                    "definir", "usa", "use", "usar", "poe", "ponha", "coloca", "coloque", "adiciona", "adicione", "adicionar",
                    "inclui", "inclua", "remove", "remova", "remover", "apaga", "apague", "apagar", "tira", "tire", "tirar",
                    "exclui", "exclua", "excluir", "cria", "crie", "criar", "edita", "edite", "editar", "substitui",
                    "substitua", "corrige", "corrija", "limpa", "limpe", "renomeia", "renomeie", "acrescenta"})
_INTERROGATIVAS = frozenset({"qual", "quais", "como", "onde", "quem", "quando", "quanto", "quantos", "quantas", "porque"})
# "o campo valor", "a fórmula margem", "o parâmetro data_ini": quem vem logo depois é o nome (2.32).
_NOME_DA_COISA = re.compile(r"\b(campo|par[âa]metro|vari[áa]vel|f[óo]rmula|tabela|coluna|total)\s+([\wÀ-ÿ]{2,})", re.IGNORECASE)
_NAO_E_NOME = frozenset({"certo", "certa", "correto", "correta", "errado", "errada", "vazio", "vazia", "nulo", "nula", "novo", "nova",
                         "devo", "deve", "posso", "pode", "preciso", "melhor", "sai", "saem", "vem", "nao", "ideal", "calculado",
                         "calculada", "numerico", "numerica", "obrigatorio", "opcional", "fica", "aparece", "serve", "faz"})
# Palavras que cabem numa pergunta sobre o que está aberto sem mudar o assunto dela.
_DO_QUE_ESTA_ABERTO = frozenset({"aberto", "aberta", "atual", "sao", "tem", "ha", "existe", "existem", "esta", "estao",
                                 "quantos", "quantas", "quanto", "usa", "ele", "ela", "nele", "nela", "nesse", "nessa",
                                 "neste", "nesta", "desse", "dessa", "deste", "desta", "todos", "todas", "mostra",
                                 "relatorio", "ou", "foi", "deu"})

# Estados (tipo "uf", 2.25): pelo nome ou pela sigla.
_ESTADOS = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE",
    "distrito federal": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA", "mato grosso do sul": "MS",
    "mato grosso": "MT", "minas gerais": "MG", "minas": "MG", "paraiba": "PB", "parana": "PR", "pernambuco": "PE",
    "piaui": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN", "rio grande do sul": "RS", "rondonia": "RO",
    "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP", "sergipe": "SE", "tocantins": "TO",
}
_SIGLAS = frozenset([*_ESTADOS.values(), "PA"])
_PARA = frozenset({"para", "pra", "ate", "destino", "cliente"})
_DE = frozenset({"de", "do", "da", "desde", "origem", "saindo", "sai"})
_LUGAR = frozenset({"em", "no", "na"})


def extrair_ufs(mensagem: str) -> tuple[list[tuple[str, str | None]], str]:
    """
    Os estados citados, na ordem, com o lado que a frase indica ("destino" depois de "para", "origem"
    depois de "de"), e a mensagem sem eles. Sigla em minúsculas só conta logo depois de "de" ou "para"
    ("de sp para ba"); "Pará" só com acento, porque "para" é preposição.
    """
    palavras = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[\wÀ-ÿ'-]+", mensagem)]
    norm = [normalizar(p) for _, _, p in palavras]
    achados, usadas, i = [], set(), 0
    while i < len(palavras):
        uf, tamanho = None, 1
        for nome in sorted(_ESTADOS, key=lambda n: -len(n.split())):
            partes = nome.split()
            if norm[i:i + len(partes)] == partes:
                uf, tamanho = _ESTADOS[nome], len(partes)
                break
        original = palavras[i][2]
        recuo = 2 if i >= 2 and norm[i - 1] in ("a", "o") else 1      # "para a Bahia", "para o Pará"
        anterior = norm[i - recuo] if i >= recuo else ""
        if uf is None and original == "Pará":
            uf = "PA"
        if uf is None and original.upper() in _SIGLAS and (original.isupper() or anterior in _PARA | _DE):
            uf = original.upper()
        if uf:
            lado = "destino" if anterior in _PARA else "origem" if anterior in _DE else None
            # "para empresas do Paraná", "para um mercado na Bahia": o "para" de pouco antes manda.
            if lado != "destino" and anterior in _DE | _LUGAR and _PARA & set(norm[max(0, i - recuo - 3):i - recuo]):
                lado = "destino"
            achados.append((uf, lado))
            usadas.update(range(i - (recuo if lado else 0), i + tamanho))
            i += tamanho
        else:
            i += 1
    if not achados:
        return [], mensagem
    resto, fim = [], 0
    for j, (ini, fim_palavra, _) in enumerate(palavras):
        if j in usadas:
            resto.append(mensagem[fim:ini])
            fim = fim_palavra
    resto.append(mensagem[fim:])
    return achados, " ".join("".join(resto).split())


def _distribuir_ufs(achados: list[tuple[str, str | None]], nomes: list[tuple[str, str | None]]) -> dict[str, str]:
    """Cada parâmetro uf recebe um estado: primeiro os que dizem o lado ("lado" no manifesto), depois na ordem."""
    if len(achados) == 1 and achados[0][1] is None:      # "quanto é em MG": a operação é dentro do estado
        return {nome: achados[0][0] for nome, _ in nomes}
    livres, valores = list(achados), {}
    for nome, lado in nomes:
        escolhido = next((a for a in livres if lado and a[1] == lado), None)
        if escolhido:
            valores[nome] = escolhido[0]
            livres.remove(escolhido)
    for nome, _ in nomes:
        if nome not in valores and livres:
            valores[nome] = livres.pop(0)[0]
    return valores


# 2026-03-01 | 01/03/2027 | 1/3 | hoje | amanhã | ontem
_DATA = re.compile(
    r"\b(?:(\d{4})-(\d{1,2})-(\d{1,2})"
    r"|(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?"
    r"|(hoje|amanh[ãa]|ontem)"
    r"|(\d{1,2})[ºo°]?\s+de\s+(janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|setembro|outubro"
    r"|novembro|dezembro)(?:\s+de\s+(\d{4}))?)\b",
    re.IGNORECASE,
)
_MESES = {m: i for i, m in enumerate(("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho",
                                      "agosto", "setembro", "outubro", "novembro", "dezembro"), 1)}
_RELATIVAS = {"hoje": 0, "amanha": 1, "amanhã": 1, "ontem": -1}
_NUMERO = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)?(?![\w])")


# --------------------------------------------------------------- caminhos
def pastas_ferramentas() -> list[Path]:
    """Pastas de manifestos: sistema primeiro, usuário depois (o do usuário prevalece)."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return [Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Jano" / "ferramentas",
                Path(local) / "Jano" / "ferramentas"]
    dados = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return [Path("/usr/share/jano/ferramentas"), Path(dados) / "jano" / "ferramentas"]


def pasta_execucao() -> Path:
    """Pasta privada onde cada ferramenta aberta deixa porta e token."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / "Jano" / "ponte"
    estado = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(estado) / "jano" / "ponte"


def registrar_assistente(versao: str, executavel: str, pasta: Path | None = None,
                         argumentos: list[str] | None = None,
                         pasta_trabalho: str | None = None) -> Path | None:
    """
    Grava (ou atualiza) o manifesto `aprendiz.json` no nível do usuário.

    O Aprendiz faz isso a cada abertura: assim o caminho do executável fica
    sempre certo, mesmo se a pasta do programa mudar. As ferramentas só
    mostram o botão "Perguntar ao Aprendiz" se este arquivo existir.
    Nunca impede o Aprendiz de abrir: em caso de erro, devolve None.
    """
    pasta = pasta if pasta is not None else pastas_ferramentas()[-1]
    manifesto = {
        "ponte": VERSAO_PONTE, "papel": "assistente", "id": "aprendiz",
        "nome": "Aprendiz", "versao": versao, "executavel": executavel,
        "abrir_em_ferramenta": argumentos or ["-m", "aprendiz", "--ferramenta", "{id}"],
    }
    if pasta_trabalho:
        manifesto["pasta_trabalho"] = pasta_trabalho
    destino = pasta / "aprendiz.json"
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        try:
            if json.loads(destino.read_text(encoding="utf-8")) == manifesto:
                return destino          # já está certo: não reescreve
        except (OSError, ValueError):
            pass
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(destino)     # troca atômica: ninguém lê um arquivo pela metade
        return destino
    except OSError:
        return None


def registrar_no_sistema(versao: str) -> Path | None:
    """
    Manifesto no nível da MÁQUINA (C:\\ProgramData\\Jano\\ferramentas ou /usr/share/jano/ferramentas),
    gravado pelo instalador (.msi, .deb, .rpm) com permissão de administrador. Vale para todos os
    usuários desde a instalação, sem precisar abrir o Aprendiz antes: numa empresa, quem instala
    (a conta da TI) não é quem usa.
    """
    executavel, argumentos, pasta_trabalho = comando_de_abertura()
    return registrar_assistente(versao, executavel, pastas_ferramentas()[0], argumentos, pasta_trabalho)


def remover_do_sistema() -> None:
    """Tira o manifesto da máquina (desinstalação). A pasta só sai se ficar vazia."""
    pasta = pastas_ferramentas()[0]
    try:
        (pasta / "aprendiz.json").unlink(missing_ok=True)
        pasta.rmdir()
    except OSError:
        pass


def comando_de_abertura() -> tuple[str, list[str], str]:
    """
    Como uma ferramenta abre o Aprendiz: (executável, argumentos, pasta de trabalho).

    O pacote `aprendiz` não é instalado no Python do .venv: `python -m aprendiz`
    só funciona de dentro da pasta do projeto (é o que executar.sh faz com o cd).
    Por isso o manifesto leva a `pasta_trabalho`. No executável empacotado
    (PyInstaller), o próprio executável já é o Aprendiz.
    """
    if getattr(sys, "frozen", False):
        return sys.executable, ["--ferramenta", "{id}"], str(Path(sys.executable).parent)
    raiz = Path(__file__).resolve().parents[2]      # aprendiz/capacidades/ponte.py → raiz
    return executavel_python(), ["-m", "aprendiz", "--ferramenta", "{id}"], str(raiz)


def executavel_python() -> str:
    """O Python que está rodando o Aprendiz (no Windows, a versão sem console)."""
    atual = Path(sys.executable)
    if os.name == "nt":
        sem_console = atual.with_name("pythonw.exe")
        if sem_console.exists():
            return str(sem_console)
    return str(atual)


# --------------------------------------------------------------- extração
def extrair_datas(texto: str, hoje: date) -> tuple[list[str], str]:
    """Datas na ordem em que aparecem (AAAA-MM-DD) e o texto sem elas."""
    datas: list[str] = []

    def trocar(m: re.Match) -> str:
        try:
            if m.group(1):
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            elif m.group(4):
                ano = m.group(6)
                ano = hoje.year if ano is None else int(ano) + (2000 if len(ano) == 2 else 0)
                d = date(ano, int(m.group(5)), int(m.group(4)))
            elif m.group(8):         # "2 de janeiro de 2028", "1º de março"
                mes = _MESES[m.group(9).lower().replace("ç", "c")]
                d = date(int(m.group(10)) if m.group(10) else hoje.year, mes, int(m.group(8)))
            else:
                d = hoje + timedelta(days=_RELATIVAS[m.group(7).lower()])
        except ValueError:          # 31/02, por exemplo: não é data, fica no texto
            return m.group(0)
        datas.append(d.isoformat())
        return " "

    return datas, _DATA.sub(trocar, texto)


# Código: com pontos (0901.21.00, 5.102.01) ou 8 dígitos ou mais seguidos (NCM 09012100, chave de acesso).
_CODIGO = re.compile(r"(?<![\d.,])(?:\d+(?:\.\d+){2,}|\d{8,})(?![\d.,])")


def extrair_numeros(texto: str) -> list[int | float]:
    """
    Números na ordem em que aparecem. Com algarismos no texto, vale o que está
    escrito ("2,5" → 2.5); sem algarismos, os números por extenso ("dois" → 2).
    """
    texto = _CODIGO.sub(" ", texto)       # 0901.21.00 é um código, não o número 901,21
    achados = _NUMERO.findall(texto)
    if not achados:
        achados = [t for t in normalizar(texto).split() if t.isdigit()]
    numeros: list[int | float] = []
    for bruto in achados:
        valor = bruto.replace(",", ".")
        numeros.append(float(valor) if "." in valor else int(valor))
    return numeros


def _sem_valores(texto: str) -> str:
    """O "esqueleto" da frase: normalizada, sem datas nem números."""
    _, texto = extrair_datas(texto, date(2000, 1, 1))
    return " ".join(t for t in normalizar(texto).split() if not t.isdigit())


def _e_troca_de_letras(palavra: str, certa: str) -> bool:
    """
    Erro de digitação claro: letras vizinhas trocadas ("slq" → "sql"), ou uma letra a mais, a menos ou
    diferente numa palavra de 5 letras ou mais ("conulta" → "consulta"). Singular e plural não são erro.
    """
    if palavra == certa or palavra + "s" == certa or certa + "s" == palavra or palavra[:1] != certa[:1]:
        return False
    if len(palavra) == len(certa) and len(palavra) >= 3:
        dif = [i for i, (a, b) in enumerate(zip(palavra, certa)) if a != b]
        if len(dif) == 2 and dif[1] == dif[0] + 1 and palavra[dif[0]] == certa[dif[1]] and palavra[dif[1]] == certa[dif[0]]:
            return True
    return min(len(palavra), len(certa)) >= 5 and OSA.distance(palavra, certa, score_cutoff=1) <= 1


def _corrigir(texto: str, vocabulario: set[str], corretas: set[str]) -> str:
    """O texto (já normalizado) com os erros de digitação das palavras em `corretas` consertados."""
    saida = []
    for t in texto.split():
        if t not in vocabulario and t not in _VAZIAS and not t.isdigit():
            t = next((c for c in sorted(corretas) if _e_troca_de_letras(t, c)), t)
        saida.append(t)
    return " ".join(saida)


def _resposta_curta(mensagem: str) -> set[str]:
    return set(normalizar(mensagem).split()[:3])


# --------------------------------------------------------------- pedido
@dataclass
class Pedido:
    ferramenta: str
    acao: str
    parametros: dict[str, Any] = field(default_factory=dict)
    falta: list[str] = field(default_factory=list)
    confirmado: bool = False
    nota: int = 0                   # semelhança com o exemplo escolhido (0–100)

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Pedido":
        campos = cls.__dataclass_fields__
        return cls(**{k: v for k, v in dados.items() if k in campos})


class ErroPonte(Exception):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem


# --------------------------------------------------------------- ponte
class Ponte:
    def __init__(self, pastas: list[Path] | None = None, execucao: Path | None = None,
                 hoje: Callable[[], date] = date.today):
        self._pastas = pastas
        self._execucao = execucao
        self._hoje = hoje
        # Frases que o dono ensinou para cada ação ({ferramenta: {ação: [frases]}}), guardadas pelo
        # assistente no banco e postas aqui antes de cada interpretação (2.16).
        self.frases_do_dono: dict[str, dict[str, list[str]]] = {}
        # Conexões só em 127.0.0.1: nunca passam por proxy configurado no sistema.
        self._abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    # ---- descoberta
    def ferramentas(self) -> dict[str, dict[str, Any]]:
        """Manifestos válidos de ferramentas instaladas, por id."""
        encontradas: dict[str, dict[str, Any]] = {}
        for pasta in self._pastas if self._pastas is not None else pastas_ferramentas():
            if not pasta.is_dir():
                continue
            for arquivo in sorted(pasta.glob("*.json")):
                try:
                    dados = json.loads(arquivo.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if (isinstance(dados, dict) and dados.get("ponte") == VERSAO_PONTE
                        and dados.get("papel") == "ferramenta"
                        and dados.get("id") == arquivo.stem):
                    encontradas[dados["id"]] = dados
        return encontradas

    def manifesto(self, ferramenta: str) -> dict[str, Any] | None:
        return self.ferramentas().get(ferramenta)

    def addon_da_ferramenta(self, ferramenta: str | None) -> str | None:
        """O addon que a ferramenta recomenda (campo `addon_recomendado` do manifesto), se houver."""
        m = self.manifesto(ferramenta) if ferramenta else None
        return (m or {}).get("addon_recomendado") or None

    def acao(self, ferramenta: str, nome: str) -> dict[str, Any] | None:
        for acao in (self.manifesto(ferramenta) or {}).get("acoes", []):
            if acao.get("nome") == nome:
                return acao
        return None

    @staticmethod
    def e_consulta(acao: dict[str, Any]) -> bool:
        """A ação só lê o que está na tela (2.27)? Uma pergunta pode chamá-la; as outras, só um pedido."""
        if "consulta" in acao:
            return acao["consulta"] is True and not acao.get("confirmar")
        return bool(_NOME_DE_CONSULTA.match(str(acao.get("nome", "")))) and not acao.get("confirmar") and not acao.get("parametros")

    def pergunta_da_tela(self, mensagem: str, *pedidos: Pedido) -> bool:
        """
        A mensagem pergunta só o que estas ações de consulta mostram: "qual o slq do relatório aberto?". Toda
        palavra precisa ser da ação, vazia, um erro de digitação ou um nome do relatório (COD_PEDIDO):
        "qual a diferença entre campo e parâmetro?" tem "diferença" e continua dúvida. Um número curto é o do item
        ("qual o ncm do item 2?"); um ano ou uma data ("a cbs em 2027") fala da regra, não da tela.
        """
        exemplos: list[list[str]] = []
        conhecidas: set[str] = set()
        for pedido in pedidos:
            acao = self.acao(pedido.ferramenta, pedido.acao) or {}
            if not self.e_consulta(acao):
                return False
            proprias = self.frases_do_dono.get(pedido.ferramenta, {}).get(pedido.acao, [])
            exemplos += [normalizar(e).split() for e in [*acao.get("exemplos", []), *proprias]]
            conhecidas |= {t for p in acao.get("palavras", []) for t in normalizar(str(p)).split()}
        if _CONCEITO.match(normalizar(mensagem)) and not any(_CONCEITO.match(" ".join(e)) for e in exemplos):
            return False
        conhecidas |= {t for e in exemplos for t in e}
        # "onde o campo valor é usado?": a palavra logo depois do nome da coisa é a coisa (2.32)
        if any(e.get("tipo") == "texto" for p in pedidos for e in (self.acao(p.ferramenta, p.acao) or {}).get("parametros", {}).values()):
            mensagem = _NOME_DA_COISA.sub(lambda m: m[0] if normalizar(m[2]) in conhecidas | _VAZIAS | _DO_QUE_ESTA_ABERTO | _MUDAR
                                          or normalizar(m[2]) in _NAO_E_NOME else m[1], mensagem)
        mensagem = re.sub(r"\$[FPV]\{\w+\}|\b\w*[A-Za-z]\w*_\w+\b|\b(?!SQL\b)[A-Z][A-Z\d]{2,}\b", " ", mensagem)
        palavras = _corrigir(normalizar(mensagem), conhecidas, conhecidas).split()
        return any(t in conhecidas for t in palavras) and all(
            t in conhecidas or t in _VAZIAS or t in _DO_QUE_ESTA_ABERTO or (t.isdigit() and len(t) <= 3) for t in palavras)

    @staticmethod
    def _manda_mostrar(alvo: str, acao: dict[str, Any]) -> bool:
        """A frase abre com um verbo de pedido: "mostra", "lista", ou o de um exemplo ("resume", "confere")."""
        palavras = alvo.split()[1:] if alvo.startswith("me ") else alvo.split()
        if not palavras or palavras[0] in (_VAZIAS | _DO_QUE_ESTA_ABERTO) - _VER or _PERGUNTA.match(alvo):
            return False
        return palavras[0] in _VER or any(normalizar(e).split()[:1] == palavras[:1] for e in acao.get("exemplos", []))

    @staticmethod
    def _so_pergunta(alvo: str, acao: dict[str, Any]) -> bool:
        """
        A frase quer ver ou saber, e a ação muda alguma coisa: "o relatório está em retrato?" não põe em
        retrato, "mostra a consulta" não troca a consulta. Vale o comando se um exemplo dele começa igual.
        """
        primeira = alvo.split()[0]
        abre_igual = any(normalizar(e).split()[:1] == [primeira] for e in acao.get("exemplos", []))
        return not abre_igual and (primeira in _VER or bool(_PERGUNTA_ESTADO.match(alvo)))

    # ---- interpretação
    def interpretar(self, mensagem: str, ferramenta: str) -> Pedido | None:
        """Pedido para a ferramenta ativa, ou None se a mensagem não é um comando dela."""
        manifesto = self.manifesto(ferramenta)
        if not manifesto:
            return None
        alvo = _sem_valores(mensagem)
        if not alvo:
            return None
        # Erro de digitação numa palavra que a ferramenta conhece: "qual o slq do relatório?" (2.27). Só para
        # escolher a ação: os valores (nome de campo, produto) saem da frase como a pessoa escreveu.
        acoes = manifesto.get("acoes", [])
        chaves = {t for a in acoes for p in a.get("palavras", []) for t in normalizar(str(p)).split() if len(t) >= 3}
        vocabulario = chaves | {t for a in acoes for e in a.get("exemplos", []) for t in normalizar(e).split()}
        alvo = _corrigir(alvo, vocabulario, chaves)
        curta = len(alvo.split()) < 3   # "soma" casaria com tudo no token_set
        melhor, nota, do_dono, inteira = None, 0, False, 0
        ensinadas = self.frases_do_dono.get(ferramenta, {})
        for acao in acoes:
            # Quem pergunta não muda nada, e quem manda mudar não quer só ver ("troca o sql" não mostra o sql).
            if alvo.split()[0] in _MUDAR if self.e_consulta(acao) else self._so_pergunta(alvo, acao):
                continue
            proprias = ensinadas.get(acao.get("nome"), [])
            # Uma pergunta ou frase solta só chama a consulta se falar apenas do que ela mostra: "quais parâmetros
            # devo criar?" e "os campos estão cortando" são dúvidas. Um pedido ("lista…", "confere…") não precisa
            # disso. Fora dela, vale a segunda melhor: "qual o ncm do item café?" procura o NCM do café.
            fora = acao.get("consulta") is True and not self._manda_mostrar(alvo, acao) \
                and not self.pergunta_da_tela(mensagem, Pedido(ferramenta, acao["nome"]))
            for exemplo in proprias if fora else [*acao.get("exemplos", []), *proprias]:
                base = _sem_valores(exemplo)
                n = fuzz.token_sort_ratio(alvo, base) if curta else max(
                    fuzz.token_set_ratio(alvo, base), fuzz.token_sort_ratio(alvo, base))
                # Comando curto que é o começo do exemplo ("compila" → "compila o relatório"): vale (2.15),
                # para "põe em paisagem e compila". Só o verbo do começo conta: "nota" não é "calcula a nota".
                if curta and base.split()[:1] == alvo.split()[:1] and set(alvo.split()) <= set(base.split()):
                    n = max(n, LIMIAR_ACAO + 10)
                # Frase que começa com o mesmo verbo do exemplo, e o verbo é uma das `palavras` da ação
                # ("adiciona o café com valor 25,90" ~ "adiciona o produto na nota"): chega ao limiar.
                elif (base.split()[:1] == alvo.split()[:1]
                      and alvo.split()[0] in {normalizar(str(w)) for w in acao.get("palavras", [])}):
                    n = max(n, LIMIAR_ACAO)
                # Empate (as duas frases "contêm" a mensagem): vale a mais parecida por inteiro. "resume a
                # conferência da nota" é resumir_conferencia, e não "resume a nota" com palavras a mais (2.25).
                completa = fuzz.token_sort_ratio(alvo, base)
                if int(n) > nota or (int(n) == nota and completa > inteira):
                    melhor, nota, do_dono, inteira = acao, int(n), exemplo in proprias, completa
        if melhor is None or nota < LIMIAR_ACAO:
            return None
        # Uma frase que o próprio dono ensinou dispensa as `palavras` da ação ("fecha a conta" → calcular_nota).
        if not (do_dono and nota >= LIMIAR_FRASE_DO_DONO) and not (
                self._tem_palavra_da_acao(mensagem, melhor) or self._tem_palavra_da_acao(alvo, melhor)):
            return None   # parecia o comando, mas é uma dúvida: segue para a base de conhecimento
        pedido = Pedido(ferramenta, melhor["nome"], nota=nota)
        proprias = ensinadas.get(melhor.get("nome"), [])
        self._preencher(pedido, {**melhor, "exemplos": [*melhor.get("exemplos", []), *proprias]}, mensagem)
        return pedido

    def _tem_palavra_da_acao(self, mensagem: str, acao: dict[str, Any]) -> bool:
        """
        `palavras` (opcional no manifesto): a frase precisa ter ao menos uma delas,
        ou uma data quando a ação recebe data. Sem isso, "qual a diferença entre
        CST e cClassTrib?" seria lida como "qual a diferença de imposto entre…".
        """
        palavras = acao.get("palavras")
        if not palavras:
            return True
        texto = f" {normalizar(mensagem)} "
        if any(f" {normalizar(str(p))} " in texto for p in palavras):
            return True
        recebe_data = any(e.get("tipo") == "data" for e in acao.get("parametros", {}).values())
        return recebe_data and bool(extrair_datas(mensagem, self._hoje())[0])

    @staticmethod
    def texto_que_sobra(mensagem: str, acao: dict[str, Any]) -> str | None:
        """
        O valor de um parâmetro de texto dito na própria frase: as palavras da
        mensagem que não estão em nenhum exemplo da ação, sem datas, números nem
        palavras vazias nas pontas. "qual a diferença de imposto do chocolate
        entre hoje e 01/03/2027" → "chocolate". None se não sobrar nada.
        """
        # Depois de dois-pontos, o texto vai exatamente como foi escrito: uma consulta SQL ou um nome
        # com pontuação não pode perder vírgulas, aspas, * ou = ("usa esta consulta: select a, b from t").
        if ":" in mensagem:
            depois = mensagem.split(":", 1)[1].strip()
            if depois and not re.fullmatch(r"\d{2}.*", depois):     # "10:30" é hora, não texto
                return depois
        _, sem_datas = extrair_datas(mensagem, date(2000, 1, 1))
        # Um código com pontos (NCM 0901.21.00, CFOP 5.102.01) é o valor, inteiro: não é número nem data.
        codigo = _CODIGO.search(sem_datas)
        if codigo:
            return codigo.group()
        conhecidas = {t for ex in acao.get("exemplos", []) for t in normalizar(ex).split()}
        # "filtra as notas por data": numa ação que se pede "por um campo", o campo vem depois do "por".
        if any(re.search(r"\b(por um|pelo) campo\b", normalizar(ex)) for ex in acao.get("exemplos", [])):
            opcoes = {normalizar(str(o)) for e in acao.get("parametros", {}).values() for o in e.get("opcoes", [])}
            # "... no Oracle": a opção do fim já foi lida e tirada, e sobra o "no"
            fim = re.search(r"\b(?:por|pelo|pela)\s+(?:campo\s+)?([\wÀ-ÿ]+)(?:\s+(?:no|na|em|para))?[\s?!.]*$", sem_datas, re.IGNORECASE)
            if fim and normalizar(fim[1]) not in conhecidas | opcoes and not fim[1].isdigit():
                return fim[1]
        sobra: list[str] = []
        for original in re.findall(r"[\wÀ-ÿ'-]+", sem_datas):
            chave = normalizar(original)
            if not chave or chave.isdigit() or chave in conhecidas:
                if sobra:          # a sobra é um trecho só: o que vem depois de um buraco já é outra coisa
                    sobra.append("|")
                continue
            sobra.append(original)
        trechos = [t.strip() for t in " ".join(sobra).split("|")]

        def nome(palavra: str) -> bool:
            """Um campo chamado DATA é um nome, e não a palavra "data" (se a frase não está toda em maiúsculas)."""
            return len(palavra) > 2 and palavra.isupper() and not mensagem.isupper()
        candidatos = []
        for trecho in trechos:
            palavras = trecho.split()
            while palavras and normalizar(palavras[0]) in _VAZIAS and not nome(palavras[0]):
                palavras.pop(0)
            while palavras and normalizar(palavras[-1]) in _VAZIAS and not nome(palavras[-1]):
                palavras.pop()
            if palavras:
                candidatos.append(" ".join(palavras))
        return max(candidatos, key=len) if candidatos else None

    def _preencher(self, pedido: Pedido, acao: dict[str, Any], mensagem: str) -> None:
        # Estados (2.25): saem da frase antes de tudo, para não virarem parte do nome do produto.
        ufs = [(n, e.get("lado")) for n, e in acao.get("parametros", {}).items() if e.get("tipo") == "uf"]
        if ufs:
            achados, mensagem = extrair_ufs(mensagem)
            pedido.parametros.update(_distribuir_ufs(achados, ufs))
        datas, sem_datas = extrair_datas(mensagem, self._hoje())
        numeros = extrair_numeros(sem_datas)
        palavras = set(normalizar(mensagem).split())
        for nome, espec in acao.get("parametros", {}).items():
            tipo = espec.get("tipo")
            if tipo == "data" and datas:
                pedido.parametros[nome] = datas.pop(0)
            elif tipo in _NUMERICOS and numeros:
                valor = numeros.pop(0)
                pedido.parametros[nome] = int(valor) if tipo == "inteiro" else valor
            elif tipo == "escolha":
                for opcao in espec.get("opcoes", []):
                    if set(normalizar(str(opcao)).split()) <= palavras:
                        pedido.parametros[nome] = opcao
                        break
        # Texto: só quando a ação tem UM parâmetro de texto (senão não dá para saber qual é qual).
        textos = [n for n, e in acao.get("parametros", {}).items() if e.get("tipo") == "texto"]
        if len(textos) == 1 and textos[0] not in pedido.parametros:
            # A opção escolhida não faz parte do texto: "adiciona o campo total decimal" → nome "total".
            usadas = {t for n, e in acao.get("parametros", {}).items() if e.get("tipo") == "escolha"
                      and n in pedido.parametros for t in normalizar(str(pedido.parametros[n])).split()}
            if usadas:
                # Um trecho curto depois da vírgula que só diz a opção sai inteiro: ", quem vende é a indústria" (2.25).
                partes = mensagem.split(",")
                mensagem = ",".join([partes[0]] + [p for p in partes[1:]
                                                   if not (len(p.split()) <= 6 and usadas & set(normalizar(p).split()))])
                mensagem = " ".join(w for w in mensagem.split() if normalizar(w).strip(" ?!.,") not in usadas)
            valor = self.texto_que_sobra(mensagem, acao)
            if valor:
                pedido.parametros[textos[0]] = valor
        pedido.falta = [nome for nome, espec in acao.get("parametros", {}).items()
                        if espec.get("obrigatorio") and nome not in pedido.parametros]

    def dividir(self, mensagem: str, ferramenta: str) -> list[Pedido] | None:
        """
        Dois ou três comandos numa frase (2.15): "adiciona o café com valor 25,90 e calcula a nota",
        "põe em paisagem e compila", "calcula o café em 01/07/2027 e depois em 01/01/2028" (a segunda
        parte repete a primeira com a data nova). Só divide quando TODAS as partes são comandos; senão
        devolve None e a frase é tratada inteira ("entre hoje e 01/03/2027" não é dois pedidos).
        """
        # Depois de dois-pontos vem um texto literal (uma consulta SQL tem vírgulas): ali não se divide.
        limite = mensagem.find(":") if ":" in mensagem else len(mensagem)
        posicoes = [m for m in _SEPARADOR.finditer(mensagem) if m.start() < limite]
        if not posicoes:
            return None
        melhores: list[Pedido] | None = None
        melhor_chave: tuple[int, int] = (0, 0)
        # Tenta cada combinação de até dois cortes, da esquerda para a direita.
        cortes = [[a] for a in posicoes] + [[a, b] for i, a in enumerate(posicoes) for b in posicoes[i + 1:]]
        for corte in cortes:
            partes, inicio = [], 0
            for m in corte:
                partes.append(mensagem[inicio:m.start()])
                inicio = m.end()
            partes.append(mensagem[inicio:])
            partes = [p.strip(" ,;.") for p in partes]
            if any(not p for p in partes):
                continue
            pedidos: list[Pedido] = []
            for i, parte in enumerate(partes):
                pedido = self.interpretar(parte, ferramenta)
                if pedido is None and pedidos:
                    pedido = self.repetir(pedidos[-1], "e " + parte if not parte.lower().startswith("e ") else parte)
                if pedido is None:
                    break
                pedidos.append(pedido)
            else:
                # Entre as divisões possíveis, a que deixa menos coisa faltando ("entre hoje e 01/03/2027"
                # não se parte no "e"); empatando, a com mais comandos.
                chave = (sum(len(p.falta) for p in pedidos), -len(pedidos))
                if melhores is None or chave < melhor_chave:
                    melhores, melhor_chave = pedidos, chave
        # "de onde sai e para onde vai a nota?": as partes pedem a mesma coisa, então é um pedido só.
        if melhores and all((p.acao, p.parametros) == (melhores[0].acao, melhores[0].parametros) for p in melhores):
            return None
        return melhores

    def repetir(self, ultimo: Pedido, mensagem: str) -> Pedido | None:
        """
        O último pedido executado, de novo ou com valores trocados:

            "de novo"                    → os mesmos parâmetros
            "agora para 01/01/2028"      → troca a data (a última, se a ação tem duas)
            "e com o chocolate?"         → troca o texto (o produto, o campo)
            "agora com valor 30"         → troca o número

        None se a frase não for repetição nem correção (segue o fluxo normal).
        """
        frase = normalizar(mensagem).strip(" ?!.")
        if not frase or not _REPETIR.search(frase):
            return None
        acao = self.acao(ultimo.ferramenta, ultimo.acao)
        if acao is None:
            return None
        novo = Pedido(ultimo.ferramenta, ultimo.acao, dict(ultimo.parametros), nota=ultimo.nota)
        if frase in _PURO_REPETIR:
            return novo
        resto = _REPETIR.sub("", frase).strip()
        if _PERGUNTA.search(frase) or _HIPOTESE.search(frase):
            return None
        parametros = acao.get("parametros", {})
        mudou = False
        datas, sem_datas = extrair_datas(mensagem, self._hoje())
        nomes_data = [n for n, e in parametros.items() if e.get("tipo") == "data"]
        if datas and nomes_data:
            alvo = nomes_data if len(datas) >= len(nomes_data) else nomes_data[-len(datas):]
            for nome, valor in zip(alvo, datas):
                novo.parametros[nome] = valor
            mudou = True
        numeros = extrair_numeros(sem_datas)
        for nome in [n for n, e in parametros.items() if e.get("tipo") in _NUMERICOS]:
            if not numeros:
                break
            valor = numeros.pop(0)
            novo.parametros[nome] = int(valor) if parametros[nome]["tipo"] == "inteiro" else valor
            mudou = True
        palavras = set(frase.split())
        usadas: set[str] = set()          # palavras das opções escolhidas não entram no texto
        for nome, espec in parametros.items():
            if espec.get("tipo") == "escolha":
                for opcao in espec.get("opcoes", []):
                    termos = set(normalizar(str(opcao)).split())
                    if termos <= palavras:
                        novo.parametros[nome] = opcao
                        usadas |= termos
                        mudou = True
                        break
        textos = [n for n, e in parametros.items() if e.get("tipo") == "texto"]
        if len(textos) == 1:
            # Sem as palavras de repetição no começo ("agora com", "e o"), o que sobra é o valor novo.
            prefixo = len(frase.split()) - len(resto.split())
            original = " ".join(w for w in mensagem.split()[prefixo:]
                                if normalizar(w).strip(" ?!.,") not in usadas) if resto else ""
            valor = self.texto_que_sobra(original, acao) if original else None
            if valor and len(valor.split()) <= 6:
                novo.parametros[textos[0]] = valor
                mudou = True
        return novo if mudou else None

    def mudou_de_assunto(self, pendente: Pedido, mensagem: str, opcoes: list[Any] | None = None) -> bool:
        """
        A ferramenta perguntou um texto ("Qual campo?") e a mensagem não é a resposta: é outra pergunta ou
        outro comando. Sem isto, "abre as fórmulas" virava o nome do campo, e a conversa não saía do lugar.
        Um texto livre (um título) pode ter qualquer forma: aí só vale a pergunta com "?" ou um exemplo da ação.
        """
        acao = self.acao(pendente.ferramenta, pendente.acao)
        if acao is None or not pendente.falta or acao["parametros"][pendente.falta[0]].get("tipo") != "texto":
            return False
        palavras = re.findall(r"\w+", normalizar(mensagem))
        if len(palavras) < 2:
            return False
        if palavras[0] in _INTERROGATIVAS or palavras[:2] in (["o", "que"], ["por", "que"], ["para", "que"], ["me", "explica"]):
            if opcoes or mensagem.rstrip().endswith("?"):
                return True
        if opcoes and (set(palavras) - _VAZIAS) & {w for o in opcoes for w in re.findall(r"\w+", normalizar(str(o)))}:
            return False                   # cita uma das opções
        outro = self.interpretar(mensagem, pendente.ferramenta)
        if outro is None:
            return False
        exemplos = (self.acao(outro.ferramenta, outro.acao) or {}).get("exemplos") or []
        return bool(opcoes) or any(fuzz.ratio(" ".join(palavras), normalizar(e)) >= 90 for e in exemplos)

    def continuar(self, pendente: Pedido, mensagem: str,
                  aguardando_confirmacao: bool, opcoes: list[Any] | None = None) -> Pedido | str | None:
        """
        A mensagem seguinte a uma pergunta da ponte.
        Devolve o pedido atualizado, "cancelado", ou None (não era resposta:
        segue o fluxo normal, que pode reconhecer um comando novo).
        """
        curta = _resposta_curta(mensagem)
        # "para" só cancela sozinho ("para", "pare"): em "agora para 01/01/2028" é preposição.
        if curta & (_NAO - {"para"}) or normalizar(mensagem).strip(" .!") in {"para", "pare", "para ai", "para com isso"}:
            return "cancelado"
        if aguardando_confirmacao:
            if curta & _SIM:
                pendente.confirmado = True
                return pendente
            return None
        acao = self.acao(pendente.ferramenta, pendente.acao)
        if acao is None or not pendente.falta or self.mudou_de_assunto(pendente, mensagem, opcoes):
            return None
        nome = pendente.falta[0]
        espec = acao["parametros"][nome]
        tipo = espec.get("tipo")
        if tipo == "data":
            datas, _ = extrair_datas(mensagem, self._hoje())
            valor: Any = datas[0] if datas else None
        elif tipo in _NUMERICOS:
            numeros = extrair_numeros(mensagem)
            valor = (int(numeros[0]) if tipo == "inteiro" else numeros[0]) if numeros else None
        elif tipo == "booleano":
            valor = True if curta & _SIM else None
        elif tipo == "escolha":
            palavras = set(normalizar(mensagem).split())
            valor = next((o for o in espec.get("opcoes", [])
                          if set(normalizar(str(o)).split()) <= palavras), None)
        else:                       # texto: a resposta inteira
            valor = mensagem.strip() or None
            if opcoes and valor:    # "o cliente" escolhe CLIENTE
                ditas = set(re.findall(r"\w+", normalizar(mensagem)))
                citadas = [o for o in opcoes if (w := set(re.findall(r"\w+", normalizar(str(o))))) and w <= ditas]
                valor = citadas[0] if len(citadas) == 1 else valor
        if valor is not None:
            pendente.parametros[nome] = valor
            pendente.falta = pendente.falta[1:]
        return pendente

    def o_que_posso_pedir(self, mensagem: str, ferramenta: str) -> str | None:
        """
        "O que posso pedir aqui?", "quais comandos", "ajuda": a lista das ações da ferramenta,
        com a descrição e um exemplo de cada. None se a mensagem não for essa pergunta.
        """
        manifesto = self.manifesto(ferramenta)
        texto = normalizar(mensagem)
        if not manifesto or not texto:
            return None
        if max(fuzz.ratio(texto, normalizar(p)) for p in _O_QUE_POSSO) < 85:
            return None
        # "quais são os campos?" só parece "quais são os comandos?": é uma pergunta sobre a tela (2.27).
        pedido = self.interpretar(mensagem, ferramenta)
        if pedido and self.pergunta_da_tela(mensagem, pedido):
            return None
        linhas = [f"Aqui na **{manifesto.get('nome', ferramenta)}** eu posso:"]
        for acao in manifesto.get("acoes", []):
            exemplo = (acao.get("exemplos") or [""])[0]
            linhas.append(f"- **{acao.get('descricao') or acao.get('nome')}**"
                          + (f" Por exemplo: *{exemplo}*" if exemplo else ""))
        linhas.append("Também respondo dúvidas sobre a ferramenta com o que me foi ensinado. "
                      "As sugestões acima da caixa de mensagem preenchem um exemplo para você ajustar.")
        return "\n".join(linhas)

    def titulo(self, ferramenta: str, nome: str) -> str:
        """O nome da ação para a pessoa: o "titulo" do manifesto ou, sem ele, o nome sem os sublinhados."""
        acao = self.acao(ferramenta, nome) or {}
        return str(acao.get("titulo") or "").strip() or nome.replace("_", " ").strip().capitalize()

    def valores(self, pedido: Pedido) -> str:
        """Os valores do pedido com o rótulo de cada um: "Campo da condição: DATA · Como comparar: período"."""
        especs = (self.acao(pedido.ferramenta, pedido.acao) or {}).get("parametros", {})
        partes = []
        for nome, valor in pedido.parametros.items():
            rotulo = re.split(r"[(,.:;]", str((especs.get(nome) or {}).get("descricao") or ""))[0].strip()
            partes.append(f"{rotulo or nome.replace('_', ' ')}: **{valor}**")
        return " · ".join(partes)

    def pergunta_falta(self, pedido: Pedido) -> str:
        acao = self.acao(pedido.ferramenta, pedido.acao) or {}
        espec = acao.get("parametros", {}).get(pedido.falta[0], {})
        texto = espec.get("descricao") or pedido.falta[0]
        dica = {"data": " (ex.: 01/03/2027 ou hoje)", "inteiro": " (um número)",
                "decimal": " (um número)"}.get(espec.get("tipo"), "")
        opcoes = espec.get("opcoes")
        if opcoes:
            dica = " — " + ", ".join(str(o) for o in opcoes)
        return f"Para isso preciso de mais uma informação: **{texto}**{dica}?"

    def precisa_confirmar(self, pedido: Pedido) -> bool:
        return bool((self.acao(pedido.ferramenta, pedido.acao) or {}).get("confirmar"))

    # ---- chamada
    def chamar(self, pedido: Pedido) -> dict[str, Any]:
        """Executa a ação. Devolve a resposta da ferramenta ({"ok": ...}) ou levanta ErroPonte."""
        nome = (self.manifesto(pedido.ferramenta) or {}).get("nome", pedido.ferramenta)
        pasta = self._execucao if self._execucao is not None else pasta_execucao()
        try:
            execucao = json.loads((pasta / f"{pedido.ferramenta}.json").read_text(encoding="utf-8"))
            porta = int(execucao["porta"])
            token = str(execucao["token"])
        except (OSError, ValueError, KeyError, TypeError):
            raise ErroPonte("fechada", f"A ferramenta {nome} não está aberta. Abra-a e peça de novo.")

        corpo = json.dumps({"id_pedido": secrets.token_hex(4), "acao": pedido.acao,
                            "parametros": pedido.parametros,
                            "confirmado": pedido.confirmado}).encode("utf-8")
        requisicao = urllib.request.Request(
            f"http://127.0.0.1:{porta}/ponte/acao", data=corpo, method="POST",
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json; charset=utf-8"})
        try:
            with self._abrir(requisicao, timeout=TEMPO_LIMITE) as resposta:
                return json.loads(resposta.read())
        except urllib.error.HTTPError as erro:
            try:
                return json.loads(erro.read())
            except ValueError:
                raise ErroPonte("falha_execucao", f"A {nome} devolveu um erro ({erro.code}).")
        except (OSError, ValueError):
            raise ErroPonte("fechada", f"A ferramenta {nome} não respondeu. Ela está aberta?")
