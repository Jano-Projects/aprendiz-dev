"""
Raciocínio (2.24): ler uma pergunta complexa antes de procurar a resposta.

Uma pessoa com um problema não faz uma pergunta curta. Ela conta o caso,
descreve o que deu errado e pergunta duas ou três coisas na mesma mensagem:

    "Sou do Simples, vendo para empresas e quero saber se compensa recolher
     por fora em 2027, e o que muda na minha nota"

A busca sozinha vê um saco de palavras. Aqui a mensagem vira uma LEITURA:

    trechos    cada pedaço da frase, com o papel dele: "pergunta", "sintoma"
               (algo deu errado) ou "fato" (o caso da pessoa)
    dados      o que se sabe do caso: regime=simples, cliente=empresa, ano=2027

Os dados vêm de duas fontes: os genéricos (anos e estados citados), lidos
aqui, e os de cada assunto, que os ADDONS declaram (linhas `D:`). O motor não
conhece imposto nem relatório: quem conhece é o addon da ferramenta.

Com os dados, as REGRAS dos addons (linhas `S:`) dizem o que vale naquele
caso. "regime=simples; cliente=empresa" só aparece para quem é do Simples e
vende para empresa. Nada é deduzido além do que o addon escreveu.

Este arquivo só lê e decide; quem busca e monta a resposta é
core/assistente_raciocinio.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from aprendiz.linguagem.normalizador import normalizar

MAX_PERGUNTAS = 5

# Como uma pergunta começa. Escrito com e sem acento, porque a divisão é feita no texto original
# (o texto de cada parte volta na resposta, e precisa estar como a pessoa escreveu).
_INTERROGATIVO = (
    r"(?:o\s+(?:que|q)|qual|quais|quando|a?onde|como|quanto|quantos|quantas|quem|por\s*qu[eê]|porqu[eê]|pq"
    r"|(?:para|pra|por|de|a|at[ée]|desde|em|com|a\s+partir\s+de)\s+(?:o\s+)?(?:que|qual|quais|quem|quando|onde))")
_CONSULTA = (
    r"(?:(?:eu\s+)?(?:quero|queria|gostaria\s+de|preciso|precisava)\s+(?:de\s+)?(?:saber|entender)"
    r"|me\s+(?:explica|explique|diz|diga|fala)|e\s+se\b|se\s+(?:eu|ela|ele)\b"
    r"|posso|devo|preciso|precisa|pode|podem|tenho\s+(?:que|de)|vou\s+(?:ter|pagar)|vale\s+a\s+pena|compensa"
    r"|faz\s+sentido|[ée]\s+(?:seguro|poss[ií]vel|obrigat[óo]rio|verdade|certo)|d[áa]\s+(?:para|pra)"
    r"|(?:(?:el[ae]s?|a\s+(?:ferramenta|tela|calculadora)|o\s+(?:programa|editor))\s+)"
    r"?(?:funciona|aceita|existe|faz|calcula|mostra|atualiza|avisa|entende)"
    r"|(?:tem|h[áa])\s+(?:como|jeito|(?:algum|outro)\s+jeito)|consigo|pago|recolho|cobro)")
_COMECO = re.compile(rf"^(?:e\s+|mas\s+|ent[ãa]o\s+|agora\s+)?(?:{_INTERROGATIVO}|{_CONSULTA})\b", re.IGNORECASE)
# Só as palavras de pergunta, sem "posso", "dá para"…: "como numerar páginas?" (2.26).
_PERGUNTA = re.compile(rf"^(?:e\s+|mas\s+|ent[ãa]o\s+|agora\s+)?{_INTERROGATIVO}\b", re.IGNORECASE)
_TEM_INTERROGATIVO = re.compile(rf"\b{_INTERROGATIVO}\b", re.IGNORECASE)
_FRASE = re.compile(r"(?<=[.!?;:])\s+|\n+")
_CORTE = re.compile(rf"(?:\s*,\s*(?:(?:e|mas)\s+)?|\s+(?:e|mas)\s+)(?=(?:{_INTERROGATIVO}|{_CONSULTA})\b)",
                    re.IGNORECASE)
_E = re.compile(r"\s+e\s+", re.IGNORECASE)
# "O fiscal quer saber de onde sai…": quem pergunta é outro; a pergunta é o que vem depois.
_ALGUEM_PERGUNTA = re.compile(rf"^(?P<quem>.+?)\s+(?:quer(?:em)?\s+saber|pergunt(?:a|ou|aram|am))\s+(?:(?:se|{_INTERROGATIVO})\b)",
                              re.IGNORECASE)
_SE = re.compile(r"^(?:e\s+)?se\s+", re.IGNORECASE)
# Pergunta aberta sobre o próprio caso ("o que muda para mim?"): o que responde são as regras do caso.
_ABERTA = re.compile(r"\b(?:(?:o que|que) (?:\w+ )?(?:muda|mudar|mudou|acontece)|como (?:\w+ )?fica|no meu caso"
                     r"|(?:me|nos) afeta|vale (?:para|pra) (?:mim|nos))\b")
# Continuação: "e se for para uso?", "até quando ele existe?" falam do que veio antes.
_CONTINUA = re.compile(r"^e (?:se|para|pra|com|em|no|na|quando|quem)\b|\b(?:ele|ela|eles|elas|dele|dela|isso|disso|nisso|nele|nela)\b")

# Algo deu errado, ou não saiu como a pessoa esperava (comparado sem acento).
_SINTOMA = re.compile(
    r"\b(?:deu|dando|apareceu|aparece|aparecendo|erro|falhou|falha|travou|sumiu|diverge|divergiu|divergente"
    r"|veio|vieram|saiu|sairam|recusou|reclamou|disse que|diz que"
    r"|nao (?:\w+ )?(?:bate|fecha|abre|abriu|funciona|funcionou|le|leu|baixa|baixou|compila|compilou|gera|aceita"
    r"|aceitou|mostra|calcula|carrega|consigo|consegui))\b")
# O começo de quem conta o próprio caso: "sou do Simples", "vendo cerveja", "minha nota...".
_FATO = re.compile(
    r"^(?:eu |a |o |na |no )?(?:sou|somos|tenho|temos|trabalho|vendo|vendemos|compro|comprei|compramos|presto"
    r"|prestamos|emito|emiti|emitimos|recebi|recebemos|fiz|fizemos|mudei|abri|colei|usei|instalei|quero|estou|uso"
    r"|usamos|minha|meu|minhas|meus|nossa|nosso|empresa|loja|cliente)\b")

# Palavras que não dizem assunto: uma pergunta só com elas ("o que eu faço?") depende do resto da mensagem.
_VAGAS = frozenset("""
a o as os um uma de do da dos das em no na nos nas e ou que qual quais quando onde aonde como quanto quantos quem por
porque pq para pra com sem se eu ele ela eles elas isso isto esse essa este esta meu minha me mim ja agora entao mas
fazer faco faz fazemos resolver resolvo resolve posso devo preciso tenho ter vou ser e sao esta estao seria caso aqui
saber quero queria gostaria entender explica diz cada uma um depois ainda tambem mais menos muito certo certa errado errada sei jeito
tudo todos todas vale valem mim algum alguma coisa coisas dois duas primeiro olho fica normal assim mesmo tem dar sim nao
""".split())

_ESTADOS = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE",
    "distrito federal": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA", "mato grosso do sul": "MS",
    "mato grosso": "MT", "minas gerais": "MG", "paraiba": "PB", "parana": "PR", "pernambuco": "PE", "piaui": "PI",
    "rio de janeiro": "RJ", "rio grande do norte": "RN", "rio grande do sul": "RS", "rondonia": "RO",
    "minas": "MG", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP", "sergipe": "SE", "tocantins": "TO",
}
_SIGLAS = frozenset([*_ESTADOS.values(), "PA"])
_ANO = re.compile(r"(?<![\d.,])(20[2-4]\d)(?![\d.,]*\d)")
_ANO_CURTO = re.compile(r"\b\d{1,2}/\d{1,2}/(\d{2})\b")


@dataclass
class Trecho:
    """Um pedaço da mensagem e o papel dele."""

    texto: str
    papel: str                 # "pergunta", "sintoma" ou "fato"
    vaga: bool = False         # pergunta sem assunto próprio ("e agora?", "o que eu faço?")

    @property
    def continua(self) -> bool:
        """Só se entende com o resto da mensagem ("até quando ele existe?", "e se for para uso?")."""
        return bool(_CONTINUA.search(normalizar(self.texto)))


@dataclass
class Leitura:
    """O que se entendeu da mensagem."""

    trechos: list[Trecho] = field(default_factory=list)
    dados: dict[str, list[str]] = field(default_factory=dict)    # chave → valores ditos pela pessoa
    rotulos: dict[str, str] = field(default_factory=dict)        # "chave=valor" → como dizer isso
    ditos: dict[str, str] = field(default_factory=dict)          # chave → as palavras da pessoa ("cerveja")

    def com_papel(self, papel: str) -> list[Trecho]:
        return [t for t in self.trechos if t.papel == papel]

    @property
    def partes(self) -> list[Trecho]:
        """O que precisa de resposta: as perguntas com assunto e, se algo deu errado, o que deu errado."""
        partes = [t for t in self.trechos if t.papel == "sintoma" or (t.papel == "pergunta" and not t.vaga)]
        # "Quero subtotal por vendedor e o número da página, como faço?": o assunto está no que se contou.
        if not partes:
            partes = self.com_papel("fato")
        return [p for t in partes for p in (_dois_assuntos(t) if t.papel != "pergunta" else [t])]

    @property
    def complexa(self) -> bool:
        """Mais de uma coisa a responder, ou uma pergunta que depende do caso contado."""
        perguntas = self.com_papel("pergunta")
        return bool(perguntas) and len(self.trechos) >= 2

    @property
    def aberta(self) -> bool:
        return any(_ABERTA.search(normalizar(t.texto)) for t in self.com_papel("pergunta"))

    def como_dict(self) -> dict[str, Any]:
        return {"trechos": [f"{t.papel}{' (vaga)' if t.vaga else ''}: {t.texto}" for t in self.trechos],
                "dados": {k: ", ".join(v) for k, v in self.dados.items()}}


def _dois_assuntos(trecho: Trecho) -> list[Trecho]:
    """ "sai null no endereço e o valor vem sem milhar": dois problemas na mesma frase, cada um com sua resposta."""
    for m in _E.finditer(trecho.texto):
        antes, depois = trecho.texto[:m.start()], trecho.texto[m.end():]
        if len(informativas(antes)) >= 2 and len(informativas(depois)) >= 2:
            return [Trecho(antes, trecho.papel), Trecho(depois, trecho.papel)]
    return [trecho]


# ------------------------------------------------------------------ dados do caso
def _estados(mensagem: str) -> list[str]:
    """Siglas dos estados citados, pelo nome ou pela sigla em maiúsculas ("de SP para a Bahia")."""
    achados: list[tuple[int, str]] = []
    texto = normalizar(mensagem)
    for nome in sorted(_ESTADOS, key=len, reverse=True):      # "mato grosso do sul" antes de "mato grosso"
        padrao = re.compile(rf"\b{nome}\b")
        for m in padrao.finditer(texto):
            achados.append((m.start(), _ESTADOS[nome]))
        texto = padrao.sub(lambda m: " " * len(m.group()), texto)
    if "Pará" in mensagem:                                    # sem o acento, "para" é preposição
        achados.append((mensagem.index("Pará"), "PA"))
    if not mensagem.isupper():
        achados += [(m.start(), m.group()) for m in re.finditer(r"\b[A-Z]{2}\b", mensagem) if m.group() in _SIGLAS]
    return list(dict.fromkeys(uf for _, uf in sorted(achados)))


def _padrao(forma: str) -> re.Pattern:
    """Uma forma de dizer um dado. `*` vale até três palavras: "vendo * para empresas"."""
    partes = [r"(?:\w+ ){0,3}" if p == "*" else re.escape(p) + " " for p in normalizar(forma.replace("*", " curinga "))
              .replace("curinga", "*").split()]
    return re.compile(r"(?<!nao )(?<!\w)" + "".join(partes).rstrip())


def ler_dados(mensagem: str, declarados: list[dict[str, Any]],
              ditos: dict[str, str] | None = None) -> tuple[dict[str, list[str]], dict[str, str]]:
    """
    Os dados do caso ditos na mensagem. `declarados` são as linhas `D:` dos
    addons: {"chave", "valor", "rotulo", "formas"}. Uma negação logo antes
    ("não sou do simples") não conta como o dado.
    """
    dados: dict[str, list[str]] = {}
    rotulos: dict[str, str] = {}
    texto = " ".join(normalizar(mensagem).split()) + " "
    for d in declarados:
        achado = next((m for f in d["formas"] if (m := _padrao(f).search(texto))), None)
        if achado:
            if ditos is not None and "*" not in achado.group() and d["chave"] not in ditos:
                ditos[d["chave"]] = achado.group().strip()
            valores = dados.setdefault(d["chave"], [])
            if d["valor"] not in valores:
                valores.append(d["valor"])
            if d["rotulo"] != "-":          # "-": dado que a resposta não precisa repetir
                rotulos[f"{d['chave']}={d['valor']}"] = d["rotulo"]
    anos = _ANO.findall(mensagem) + [f"20{a}" for a in _ANO_CURTO.findall(mensagem)]
    for dito, soma in (("ano que vem", 1), ("proximo ano", 1), ("este ano", 0), ("esse ano", 0)):
        if dito in texto:
            anos.append(str(date.today().year + soma))
    if anos:
        dados["ano"] = sorted(set(anos))
    ufs = _estados(mensagem)
    if ufs:
        dados["uf"] = ufs
        dados["estados"] = [str(len(ufs))]
    return dados, rotulos


_CONDICAO = re.compile(r"^\s*([a-z][a-z0-9-]*)\s*(>=|<=|!=|=)\s*([\w-]+)\s*$")


def ler_condicoes(texto: str) -> list[tuple[str, str, str]]:
    """ "regime=simples; ano>=2027" → [("regime", "=", "simples"), ("ano", ">=", "2027")]. ValueError se não der."""
    condicoes = []
    for parte in texto.split(";"):
        m = _CONDICAO.match(parte)
        if not m or (m[2] in (">=", "<=") and not m[3].isdigit()):
            raise ValueError(f"condição inválida: {parte.strip()!r} (use chave=valor, chave!=valor, chave>=número)")
        condicoes.append((m[1], m[2], m[3]))
    return condicoes


def vale(condicoes: list[tuple[str, str, str]], dados: dict[str, list[str]]) -> bool:
    """
    Todas as condições valem para o caso? Dado que a pessoa não disse nunca é
    suposto: a regra simplesmente não vale (inclusive a de `!=`).
    """
    for chave, operador, esperado in condicoes:
        valores = dados.get(chave) or []
        if operador == "=":
            ok = esperado in valores
        elif operador == "!=":
            ok = bool(valores) and esperado not in valores
        else:
            numeros = [int(v) for v in valores if v.isdigit()]
            ok = any(n >= int(esperado) if operador == ">=" else n <= int(esperado) for n in numeros)
        if not ok:
            return False
    return True


# ------------------------------------------------------------------ leitura da frase
def informativas(texto: str) -> list[str]:
    """As palavras do trecho que dizem assunto. Dos números, só anos e códigos: "10,4%" não é um assunto."""
    return [p for p in normalizar(texto).split() if p not in _VAGAS and len(p) > (3 if p.isdigit() else 2)]


def _cortar(frase: str) -> list[str]:
    """Uma frase nas suas orações: "quem paga o DIFAL | até quando ele existe"."""
    pedacos, inicio = [], 0
    for m in _CORTE.finditer(frase):
        pedacos.append(frase[inicio:m.start()])
        inicio = m.end()
    pedacos.append(frase[inicio:])
    # "o ISS é de qual cidade e o IBS vai para onde?": a palavra de pergunta não está no começo. Só
    # corta no "e" quando há uma de cada lado ("a diferença entre simulado e calculado" fica inteira).
    saida = []
    for pedaco in pedacos:
        for m in _E.finditer(pedaco):
            antes, depois = pedaco[:m.start()], pedaco[m.end():]
            if _TEM_INTERROGATIVO.search(antes) and _TEM_INTERROGATIVO.search(depois):
                saida += [antes, depois]
                break
        else:
            saida.append(pedaco)
    # "se eu abrir para a equipe, é seguro?" é uma pergunta só: a hipótese fica com o que se pergunta dela.
    juntas: list[str] = []
    for p in (p.strip(" ,;.:!") for p in saida if len(normalizar(p)) > 1):
        if juntas and _SE.match(juntas[-1]) and len(juntas) == 1:
            juntas[-1] += f", {p}"
        else:
            juntas.append(p)
    return juntas


def ler(mensagem: str, declarados: list[dict[str, Any]] | None = None) -> Leitura:
    """Lê a mensagem inteira: os trechos com o papel de cada um e os dados do caso."""
    leitura = Leitura()
    for frase in _FRASE.split(mensagem.strip()):
        if not frase.strip():
            continue
        interrogativa = frase.rstrip().endswith("?")
        frase = frase.rstrip(" ?")
        outro = _ALGUEM_PERGUNTA.match(frase)
        if outro and not _COMECO.match(frase):
            frase, interrogativa = frase[outro.end("quem"):].strip().split(" ", 1)[1], True
            frase = re.sub(r"^saber\s+", "", frase, flags=re.IGNORECASE)
        oracoes = _cortar(frase)
        for i, oracao in enumerate(oracoes):
            limpo = normalizar(oracao)
            pergunta = bool(_COMECO.match(oracao)) or (interrogativa and (
                i == len(oracoes) - 1 or bool(_TEM_INTERROGATIVO.search(oracao))))
            # "Quero homologar meu ERP" conta o caso; "quero saber se…" pergunta (está em _CONSULTA).
            if pergunta:
                papel = "pergunta"
            elif _SINTOMA.search(limpo):
                papel = "sintoma"
            elif _FATO.match(limpo) or leitura.trechos or len(limpo.split()) > 3:
                papel = "fato"
            else:
                continue
            leitura.trechos.append(Trecho(oracao, papel, papel == "pergunta" and not informativas(oracao)))
    perguntas = 0
    for t in list(leitura.trechos):
        perguntas += t.papel == "pergunta"
        if perguntas > MAX_PERGUNTAS and t.papel == "pergunta":
            leitura.trechos.remove(t)
    leitura.dados, leitura.rotulos = ler_dados(mensagem, declarados or [], leitura.ditos)
    return leitura


# ------------------------------------------------------------------ pedido pronto para a ferramenta (2.25)
_LACUNA = re.compile(r"\{(\w+)\}")
_OPCIONAL = re.compile(r"\[([^\[\]]*)\]")
_NOMES = {"cliente": {"consumidor": "consumidor final", "empresa": "empresa"},
          "finalidade": {"uso": "uso", "revenda": "empresa"},
          "quem": {"industria": "indústria", "comercio": "comércio"}}


def valores_do_caso(mensagem: str, dados: dict[str, list[str]], ditos: dict[str, str]) -> dict[str, str]:
    """O que preenche um pedido: {produto} como a pessoa disse, {origem}/{destino} pela frase, {data}, {cliente}, {quem}."""
    from aprendiz.capacidades.ponte import _distribuir_ufs, extrair_ufs
    valores: dict[str, str] = {}
    if ditos.get("item"):                       # o produto como a pessoa disse ("cerveja"), das linhas D: item=…
        valores["produto"] = ditos["item"]
    # Os outros dados valem pelo nome da chave, como a pessoa disse: D: campo=cliente → {campo} = "cliente" (2.26).
    for chave, dito in ditos.items():
        if chave not in ("item", "cliente", "finalidade", "quem"):
            valores.setdefault(chave, dito)
    ufs = _distribuir_ufs(extrair_ufs(mensagem)[0], [("origem", "origem"), ("destino", "destino")])
    valores.update(ufs)
    anos = [int(a) for a in dados.get("ano") or [] if a.isdigit() and int(a) >= 2027]
    valores["data"] = f"01/07/{max(anos) if anos else 2027}"
    for chave in ("finalidade", "cliente"):
        for valor in dados.get(chave) or []:
            if valor in _NOMES[chave]:
                valores["cliente"] = _NOMES[chave][valor]
    for valor in dados.get("quem") or []:
        valores["quem"] = _NOMES["quem"].get(valor, valor)
    return valores


def preencher_comando(modelo: str, valores: dict[str, str]) -> str | None:
    """
    "compara o imposto [de {produto}] [de {origem}] entre hoje e {data}": o trecho entre colchetes some
    se faltar o dado de dentro; uma lacuna fora dos colchetes sem dado invalida o pedido (None).
    """
    def opcional(m: re.Match) -> str:
        trecho = m.group(1)
        return trecho if all(n in valores for n in _LACUNA.findall(trecho)) else ""
    texto = _OPCIONAL.sub(opcional, modelo)
    if any(n not in valores for n in _LACUNA.findall(texto)):
        return None
    texto = _LACUNA.sub(lambda m: valores[m.group(1)], texto)
    return " ".join(texto.replace(" ,", ",").split()) or None
