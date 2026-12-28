"""
Formas de perguntar (2.31): "a conta de luz vence dia 10" responde "quando vence a
conta de luz", "que dia pago a luz", "vencimento da conta de luz"…

Quem conta um fato escreve uma frase só; quem pergunta usa outras palavras. Os addons
trazem várias perguntas para cada resposta (linhas P:); aqui o Aprendiz escreve as dele
para o que a pessoa ensinou, com regras pelo verbo da frase. O valor contado não entra
nas perguntas. A primeira da lista é a principal: dois fatos com a mesma são o mesmo
fato com outro valor (core/assistente_relato.py).
"""

from __future__ import annotations

import re

from aprendiz.capacidades import relato
from aprendiz.linguagem.normalizador import normalizar

MAX_PERGUNTAS = 10
_ARTIGO = {"o": "do", "a": "da", "os": "dos", "as": "das"}
_LUGAR = re.compile(r"\s+(?:n[oa]s?|n?um|n?uma|em|dentro|debaixo|embaixo|atr[áa]s|com|sob|perto|l[áa])\s+.+$", re.I)
_QUANDO = re.compile(r"\s+(?:em|n[oa]|dia|ontem|hoje|anteontem|semana|para|pra|[àa]s)\b.*$", re.I)
_DATA = re.compile(r"\d|\b(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|"
                   r"segunda|terca|quarta|quinta|sexta|sabado|domingo|dia)\b")
_DINHEIRO = re.compile(r"\b(?:reais|real|r\$|mensais|por mes|por hora)|r\$")
_CALCADO = re.compile(r"\b(?:sapato|tenis|calcado|bota|chinelo)\b")


def de(coisa: str) -> str:
    """"a conta de luz" → "da conta de luz"; "minha moto" → "da minha moto"."""
    primeira, _, resto = coisa.partition(" ")
    if primeira.lower() in _ARTIGO and resto:
        return f"{_ARTIGO[primeira.lower()]} {resto}"
    return f"d{'a' if primeira.lower().endswith(('a', 'as')) else 'o'} {coisa}"


def _em(coisa: str) -> str:
    """"a escola" → "na escola"; "minha moto" → "na minha moto"."""
    return re.sub(r"^d", "n", de(coisa))


def _eu(frase: str) -> list[str]:
    """Frases na 1ª pessoa: "moro em Curitiba", "guardei o passaporte na gaveta"."""
    verbo, _, resto = re.sub(r"^eu\s+", "", frase, flags=re.I).partition(" ")
    verbo, normal = verbo.lower(), normalizar(resto)
    if verbo == "moro":
        return ["onde eu moro", "em que cidade eu moro", "minha cidade", "meu endereço", "em que bairro eu moro"]
    if verbo == "nasci":
        if _DATA.search(normal):
            return ["quando eu nasci", "minha data de nascimento", "meu aniversário", "data do meu aniversário",
                    "que dia eu faço anos"]
        return ["onde eu nasci", "em que cidade eu nasci", "minha cidade natal"]
    if verbo == "trabalho":
        return ["onde eu trabalho", "meu trabalho", "meu emprego", "em que lugar eu trabalho"]
    if verbo == "estudo":
        return ["onde eu estudo", "o que eu estudo", "minha escola", "meu curso"]
    if verbo in ("calço", "visto"):
        return ["que número eu calço", "tamanho do meu sapato"] if verbo == "calço" else \
            ["que tamanho eu visto", "tamanho da minha roupa"]
    if verbo == "tenho" and normal.startswith("alergia"):
        return ["a que tenho alergia", "minha alergia", "sou alérgico a quê", "que remédio não posso tomar",
                "o que eu não posso comer"]
    if verbo in ("guardei", "deixei"):
        coisa = _LUGAR.sub("", " " + resto).strip()
        return [f"onde está {coisa}", f"onde guardei {coisa}", f"onde deixei {coisa}", f"cadê {coisa}",
                f"onde coloquei {coisa}"] if coisa else []
    if verbo == "estacionei":
        return ["onde estacionei o carro", "onde está o carro", "onde deixei o carro", "em que vaga está o carro",
                "em que andar estacionei o carro", "cadê o carro"]
    if verbo in ("comprei", "vendi", "paguei", "recebi", "troquei", "marquei", "agendei", "contratei"):
        coisa = _QUANDO.sub("", " " + resto).strip()
        if not coisa or coisa == resto.strip():
            return []
        saida = [f"quando {verbo} {coisa}", f"que dia {verbo} {coisa}", f"em que ano {verbo} {coisa}",
                 f"data {de(coisa)}"]
        return saida + ([f"quando é {coisa}", f"que horas é {coisa}"] if verbo in ("marquei", "agendei") else [])
    if verbo == "emprestei":
        coisa = re.sub(r"\s+(?:para|pra|pro|ao?|com)\s+.+$", "", " " + resto, flags=re.I).strip()
        return [f"para quem emprestei {coisa}", f"com quem está {coisa}", f"onde está {coisa}"] if coisa else []
    return []


def _coisa(s: str, verbo: str, valor: str) -> list[str]:
    """Frases sobre uma coisa ou pessoa: "a conta de luz vence dia 10"."""
    ds, n = de(s), normalizar(valor)
    if verbo.startswith("vence"):
        return [f"quando {verbo} {s}", f"vencimento {ds}", f"que dia pago {s}", f"em que mês pago {s}",
                f"até quando vale {s}"]
    if verbo.startswith("se chama"):
        return [f"nome {ds}", f"quem é {s}", f"como {verbo} {s}"]
    if verbo in ("mora", "moram"):
        return [f"onde {verbo} {s}", f"onde vive {s}", f"endereço {ds}", f"cidade {ds}", f"em que país vive {s}"]
    if verbo in ("estuda", "estudam"):
        return [f"onde {verbo} {s}", f"escola {ds}", f"o que {verbo} {s}"]
    if verbo in ("trabalha", "trabalham"):
        return [f"onde {verbo} {s}", f"trabalho {ds}", f"emprego {ds}"]
    if verbo.startswith("faz ") and "anivers" not in verbo and re.search(r"\d", verbo):
        return [f"quantos anos {s} faz", f"idade {ds}", f"aniversário {ds}"]
    if verbo.startswith(("faz ", "nasceu", "nasceram")):
        return [f"aniversário {ds}", f"que dia {s} faz anos", f"quando {s} nasceu", f"data de nascimento {ds}"]
    if verbo in ("está", "estão", "tá", "tão", "fica", "ficam"):
        return [f"onde está {s}", f"onde fica {s}", f"onde deixei {s}", f"onde guardei {s}", f"cadê {s}"]
    if verbo in ("custa", "custam", "vale", "valem", "cobra", "cobram") or (
            verbo in ("é", "são") and _DINHEIRO.search(n)):
        return [f"quanto custa {s}", f"valor {ds}", f"preço {ds}", f"quanto pago {_em(s)}", f"quanto {verbo} {s}"]
    if verbo in ("abre", "abrem", "fecha", "fecham", "começa", "começam", "termina", "terminam", "acaba", "acabam",
                 "sai", "saem", "chega", "chegam", "passa", "passam", "atende", "atendem", "vem", "vêm"):
        saida = [f"quando {verbo} {s}", f"que horas {verbo} {s}", f"horário {ds}", f"que dia {verbo} {s}", f"dia {ds}"]
        if verbo.startswith("fecha"):
            saida.append(f"até que horas {s} fica aberto")
        return saida
    if verbo in ("é", "são"):
        if _CALCADO.search(normalizar(s)):
            return [f"número {ds}", "que número eu calço", f"tamanho {ds}"]
        if re.match(r"(?:dia\s|n[oa]\s|em\s|as?\s+\d)|.*\b\d{1,2}h", n) or (_DATA.search(n) and re.search(r"[a-z]{4}", n)):
            return [s, f"quando é {s}", f"que dia é {s}", f"que horas é {s}", f"horário {ds}"]
        return [s, f"qual é {s}", f"quem é {s}", f"nome {ds}"]
    if verbo in ("mede", "pesa", "gera", "geram", "dura", "duram"):
        return [f"quanto {verbo} {s}"]
    if verbo in ("toma", "tomam"):
        return [f"que remédio {s} toma", f"remédio {ds}", f"o que {s} {verbo}"]
    if verbo in ("gosta", "gostam", "prefere", "preferem"):
        return [f"o que {s} prefere", f"do que {s} gosta", f"preferência {ds}"]
    if verbo.startswith("precisa"):
        return [f"o que {s} precisa", f"quando {s} {verbo} {valor.split()[0]}"]
    return [f"o que {s} {verbo}"]


def gerar(frase: str) -> list[str]:
    """As perguntas que a frase responde, ou [] se ela não é um fato que ele saiba ler."""
    lido = relato.ler(frase)
    if lido is None or not lido.valor:
        return []
    sujeito = lido.sujeito[:1].lower() + lido.sujeito[1:]
    frases = _coisa(sujeito, " ".join(lido.verbo.lower().split()), lido.valor) if lido.sujeito \
        else _eu(lido.frase)
    return list(dict.fromkeys(frases))[:MAX_PERGUNTAS]


def para_outra(frase: str, outra: str) -> str | None:
    """
    A pergunta principal da frase, feita para outra coisa: com "a conta de luz vence dia 10",
    "a de água" vira "quando vence a conta de água" e "o condomínio", "quando vence o condomínio".
    """
    lido = relato.ler(frase)
    if lido is None or not lido.valor:
        return None
    outra = re.sub(r"^(?:o|a|os|as)\s+(?=(?:meu|minha|nosso|nossa)s?\s)", "", outra.strip(), flags=re.I)
    m = re.match(r"^(?:o|a|os|as)\s+(d(?:e|o|a|os|as)\s+.+)$", outra, re.I)
    if m:
        nucleo = re.split(r"\s+d(?:e|o|a|os|as)\s+", lido.sujeito, maxsplit=1)
        if len(nucleo) < 2:
            return None
        outra = f"{nucleo[0]} {m[1]}"
    na_3a = {"moro": "mora", "trabalho": "trabalha", "estudo": "estuda"}   # "onde eu moro?" "e meu irmão?"
    verbo_eu = re.sub(r"^eu\s+", "", lido.frase, flags=re.I).split()[0].lower()
    if not lido.sujeito and verbo_eu in na_3a:
        geradas = _coisa(outra, na_3a[verbo_eu], lido.valor)
    elif lido.sujeito:
        geradas = _coisa(outra[:1].lower() + outra[1:], " ".join(lido.verbo.lower().split()), lido.valor)
    elif _eu(lido.frase)[:1] and _eu(lido.frase)[0].startswith("onde está"):
        geradas = [f"onde está {outra}"]
    else:
        return None
    return geradas[0] if geradas else None
