"""
Perguntas sem resposta (2.25): o que o Aprendiz não soube responder dentro de
uma ferramenta, guardado neste computador para virar conhecimento no addon dela.

O motor só acha o que alguém já escreveu no addon. As perguntas que a equipe
faz de verdade, com as palavras dela, são o melhor material para melhorar o
addon, e só aparecem quando alguém as anota. É isto que este módulo faz:

    quando     só no modo ferramenta (as conversas pessoais nunca são anotadas)
    o quê      "não sei", "não tenho certeza", a parte de uma pergunta complexa
               que ficou sem resposta e a resposta marcada com 👎
    como       a pergunta com números longos (CNPJ, CPF, chave da nota, conta)
               e e-mails já trocados por [número] e [e-mail]; a mesma pergunta
               repetida só aumenta a contagem
    quanto     até MAX_PENDENCIAS; as mais antigas saem primeiro
    para onde  para lugar nenhum: o dono exporta quando quiser (txt pronto para
               o perguntas.txt do addon, ou CSV) e pode desligar ou apagar tudo

Quem mantém o addon confere o resultado com ferramentas/conferir_pendencias.py.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from typing import Any

from aprendiz.linguagem.normalizador import normalizar

MAX_PENDENCIAS = 500
MAX_TEXTO = 600
CHAVE_DESLIGADO = "pendencias.desligado"     # na tabela meta: "1" = não anotar

MOTIVOS = {
    "nao_sabia": "não sabia",
    "incerto": "respondeu sem certeza",
    "parte_sem_resposta": "parte sem resposta",
    "nao_ajudou": "marcada como não ajudou",
}

# CNPJ, CPF, chave de acesso, conta, telefone: 8 dígitos ou mais, com ou sem pontuação.
_NUMERO = re.compile(r"(?<![\w])\d(?:[\d.\-/ ]*\d){7,}(?![\w])")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def limpar(texto: str) -> str:
    """Tira o que identifica alguém (números longos, e-mails) e corta textos enormes."""
    texto = _EMAIL.sub("[e-mail]", texto)
    texto = _NUMERO.sub("[número]", texto)
    texto = " ".join(texto.split())
    return texto[:MAX_TEXTO] + ("…" if len(texto) > MAX_TEXTO else "")


def chave(pergunta: str, ferramenta: str) -> str:
    """Perguntas iguais a menos de maiúsculas, acentos e espaços contam como uma só."""
    return f"{ferramenta}|{' '.join(normalizar(pergunta).split())}"


def motivos_da_resposta(meta: dict[str, Any]) -> list[tuple[str, str, str]]:
    """
    O que anotar de uma resposta do modo ferramenta: [(motivo, texto, detalhe)].
    `texto` é o que entra como P: no addon (a pergunta inteira ou a parte que
    faltou); `detalhe` é o contexto (a pergunta inteira, ou o que foi sugerido).
    """
    tipo, pergunta = meta.get("tipo"), meta.get("pergunta") or ""
    if tipo == "desconhecido":
        return [("nao_sabia", pergunta, "")]
    if tipo == "incerto":
        titulos = ", ".join(f.get("titulo", "") for f in meta.get("fontes") or [])
        return [("incerto", pergunta, f"sugeriu: {titulos}" if titulos else "")]
    return [("parte_sem_resposta", parte, pergunta) for parte in meta.get("sem_resposta") or []]


# ------------------------------------------------------------------ exportação
def _data(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%d/%m/%Y")
    except ValueError:
        return iso[:10]


def como_texto(itens: list[dict[str, Any]], versao_app: str) -> str:
    """
    Arquivo para quem mantém o addon: agrupado por ferramenta, cada pergunta
    numa linha P: pronta para ir ao bloco F: certo do perguntas.txt.
    """
    linhas = [
        f"# Perguntas sem resposta do Aprendiz {versao_app} · exportado em {datetime.now():%d/%m/%Y %H:%M}",
        "# Números longos e e-mails já foram trocados por [número] e [e-mail]. Revise antes de enviar.",
        "# Para cada pergunta: ache o F: certo no perguntas.txt do addon e copie a linha P: para ele,",
        "# ou crie um F: novo. Depois, confira com: python ferramentas/conferir_pendencias.py <este arquivo>",
    ]
    grupo = None
    for item in sorted(itens, key=lambda i: (i["ferramenta"], -i["vezes"], i["criada_em"])):
        if (item["ferramenta"], item["addon"]) != grupo:
            grupo = (item["ferramenta"], item["addon"])
            addon = f" · addon {item['addon']} {item['versao_addon']}".rstrip() if item["addon"] else " · sem addon"
            linhas += ["", f"# ==== {item['ferramenta']}{addon}"]
        vezes = f"{item['vezes']} vez" + ("es" if item["vezes"] > 1 else "")
        contexto = f" · {item['detalhe']}" if item["detalhe"] else ""
        linhas += [f"# {MOTIVOS.get(item['motivo'], item['motivo'])} · {vezes} · última em "
                   f"{_data(item['ultima_em'])}{contexto}", f"P: {item['texto']}"]
    return "\n".join(linhas) + "\n"


def como_csv(itens: list[dict[str, Any]]) -> str:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(["ferramenta", "addon", "versao_addon", "motivo", "pergunta", "contexto", "vezes",
                       "primeira", "ultima", "versao_app"])
    for i in itens:
        escritor.writerow([i["ferramenta"], i["addon"], i["versao_addon"], MOTIVOS.get(i["motivo"], i["motivo"]),
                           i["texto"], i["detalhe"], i["vezes"], _data(i["criada_em"]), _data(i["ultima_em"]),
                           i["versao_app"]])
    return "\ufeff" + saida.getvalue()     # o BOM faz o Excel abrir os acentos certos
