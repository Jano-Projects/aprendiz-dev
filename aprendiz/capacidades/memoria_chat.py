"""
Esquecer e corrigir pelo chat (2.20).

Ensinar sempre foi uma frase ("aprenda que a senha do wifi é casa123"); desfazer
exigia abrir a tela *Base de conhecimento*. Aqui ficam as regras que leem os
pedidos de desfazer, sem tocar no banco (quem apaga é o Assistente):

- **Esquecer**: "esquece a senha do wifi", "apaga o que eu te ensinei sobre a
  farmácia", "esquece isso" (logo depois de um ensino). Nada some sem
  confirmação: o Assistente mostra o que achou e espera "sim", "todos", os
  números ("1 e 3") ou "não".
- **Corrigir**: "na verdade a senha do wifi é casa456", "corrigindo: ...",
  "a senha do wifi mudou, agora é casa456". O fato novo SUBSTITUI o antigo de
  mesma pergunta, como o "a partir de agora…" da 2.6 (que passa a funcionar
  também sem o addon de compreensão).

Tudo é lido sobre o texto normalizado (minúsculas, sem acento), então
"Esqueça" e "esqueca" são a mesma coisa.
"""

from __future__ import annotations

import re

from aprendiz.linguagem.normalizador import normalizar

# ------------------------------------------------------------------ ESQUECER
# Só o imperativo: "excluir o pedido 5" e "como apagar registros" são dúvidas, não pedidos.
_VERBOS_FORTES = r"(?:(?<=pode )esquecer|esquece|esqueca|esquecam|desaprende|desaprenda)"
_VERBOS_FRACOS = r"(?:apaga|apague|remove|remova|deleta|delete|exclui|exclua)"
_VERBOS_ESQUECER = rf"(?P<v>{_VERBOS_FORTES}|{_VERBOS_FRACOS})"
_LIGACAO = r"(?:sobre|de|do|da|dos|das|que)"
# O que pode vir entre o verbo e o assunto: "o que eu te ensinei sobre",
# "tudo sobre", "a informação da", "a nota do"...
_MIOLO = (rf"(?P<m>(?:o\s+)?que\s+(?:eu\s+)?(?:te\s+|lhe\s+)?(?:ensinei|disse|falei|contei|passei)\s+{_LIGACAO}\s+|"
          rf"tudo\s+{_LIGACAO}\s+|"
          rf"(?:a\s+|essa\s+|esta\s+)?(?:informacao|nota|anotacao|resposta)\s+{_LIGACAO}\s+|"
          rf"{_LIGACAO}\s+)?")
_PADRAO_ESQUECER = re.compile(
    rf"^(?:por favor\s+|pode\s+|voce pode\s+|quero que voce\s+)?{_VERBOS_ESQUECER}\s+{_MIOLO}(?P<a>.+?)"
    r"(?:\s+por favor)?$")
# "esquece isso", "apaga o que você acabou de aprender": o último ensino.
_ISSO = {"isso", "isto", "essa", "esta", "esse", "este", "o ultimo", "a ultima",
         "o que voce acabou de aprender", "o que voce aprendeu agora", "o que acabei de ensinar",
         "o que eu acabei de ensinar", "o que eu acabei de te ensinar"}
ULTIMO = "\x00ultimo"   # marcador: "esquece isso"

# Assuntos que não são assunto: "esquece" sozinho ou "esquece tudo" (apagar
# a base inteira é o *Resetar memória*, com cópia de segurança).
_SEM_ASSUNTO = {"tudo", "tudo isso", "tudo que eu te ensinei", "tudo o que eu te ensinei", "a memoria",
                "sua memoria", "a base", "voce", "de mim", "a gente", "disso", "disto"}


def pedido_esquecer(mensagem: str) -> tuple[str, bool] | None:
    """
    (assunto, forte): o assunto a esquecer ("senha do wifi") ou `ULTIMO` para
    "esquece isso"; None quando a frase não é um pedido de esquecer. Perguntas
    ("você esquece as coisas?") não contam.

    `forte` = é com certeza um pedido de esquecer ("esquece…", "apaga o que eu
    te ensinei sobre…"). Os fracos ("apaga o pedido 5", "exclua os duplicados")
    também podem ser uma dúvida, e só valem se o dono ensinou algo do assunto.
    """
    if "?" in mensagem:
        return None
    m = _PADRAO_ESQUECER.match(normalizar(mensagem))
    if not m:
        return None
    assunto = m["a"].strip()
    forte = bool(re.fullmatch(_VERBOS_FORTES, m["v"]) or m["m"])
    if assunto in _ISSO:
        return ULTIMO, forte
    if assunto in _SEM_ASSUNTO or not assunto:
        return None
    return assunto, forte


_SIM = {"sim", "s", "pode", "confirmo", "confirma", "ok", "isso", "pode apagar", "pode esquecer",
        "apaga", "apague", "esquece", "esqueca", "sim pode", "sim apaga", "sim esquece", "claro"}
_TODOS = {"todos", "todas", "tudo", "os dois", "as duas", "ambos", "ambas", "todos eles", "todas elas"}
_NAO = {"nao", "n", "cancela", "cancelar", "deixa", "deixa pra la", "nenhum", "nenhuma", "nao apaga",
        "nao esquece", "melhor nao", "para"}


def ler_escolha(mensagem: str, total: int) -> str | list[int] | None:
    """
    Resposta a "Confirma?": "sim" (um item só) ou "todos" → "todos"; "não"
    → "nao"; números ("1 e 3", "o 2") → índices a partir de 0. Qualquer
    outra coisa → None: a pessoa mudou de assunto e o pedido fica para trás.
    """
    texto = normalizar(mensagem).strip()
    if texto in _NAO:
        return "nao"
    if texto in _TODOS or (texto in _SIM and total == 1):
        return "todos"
    palavras = texto.replace(",", " ").split()
    numeros = [int(p) for p in palavras if p.isdigit()]
    resto = [p for p in palavras if not p.isdigit() and p not in {"e", "o", "a", "os", "as", "so", "item",
                                                                   "itens", "numero", "sim"}]
    if numeros and not resto and all(1 <= n <= total for n in numeros):
        return sorted({n - 1 for n in numeros})
    return None


# ------------------------------------------------------------------ CORRIGIR
# Começos que dizem que o fato MUDOU ou estava errado. Lidos sobre o texto
# ORIGINAL (para manter maiúsculas e acentos do resto), sem ligar para acento.
_PREFIXO_CORRECAO = re.compile(
    r"^\s*(?:a\s+partir\s+de\s+agora|de\s+agora\s+em\s+diante|daqui\s+pr[ao]\s+frente|"
    r"daqui\s+para\s+frente|na\s+verdade|corrigindo|corrige|corrija|corre[çc][ãa]o|"
    r"retificando|errei|me\s+enganei)\s*[:,;.!-]?\s+", re.I)

# "a senha do wifi mudou, agora é casa456" / "o horário da farmácia mudou para 9h"
_PADRAO_MUDOU = re.compile(
    r"^\s*(?P<p>.+?)\s+(?:mudou|mudaram|trocou|trocaram)\s*[,:;.!-]?\s*"
    r"(?:agora\s+(?:(?P<v1>é|e|são|sao|fica|ficam)\s+)?|(?P<v2>é|são|fica|ficam|para|pra)\s+)"
    r"(?P<r>.+?)\s*[.!]?\s*$", re.I | re.S)


def tirar_prefixo_correcao(mensagem: str) -> str | None:
    """O resto da frase depois de "na verdade", "corrigindo:"... ou None."""
    m = _PREFIXO_CORRECAO.match(mensagem)
    return mensagem[m.end():].strip() if m and mensagem[m.end():].strip() else None


def frase_mudou(mensagem: str) -> tuple[str, str, str] | None:
    """
    "a senha do wifi mudou, agora é casa456" → ("a senha do wifi", "é",
    "casa456"). Precisa do "agora" ou de um verbo depois de "mudou", para
    "meu chefe mudou de setor" não virar fato.
    """
    if "?" in mensagem:
        return None
    m = _PADRAO_MUDOU.match(mensagem)
    if not m:
        return None
    verbo = (m["v1"] or m["v2"] or "é").lower()
    verbo = {"e": "é", "sao": "são", "para": "é", "pra": "é"}.get(verbo, verbo)
    return m["p"].strip(), verbo, m["r"].strip()


# ------------------------------------------------------------------ COFRE (2.20)
# "aprenda em segredo que a senha do banco é 1234", "segredo: o pin é 4321".
_SEGREDO_INICIO = re.compile(r"^\s*(?:segredo|secreto|sigiloso|privado|confidencial)\s*[:,;-]\s*", re.I)
_EM_SEGREDO = re.compile(r"\s+(?:em\s+segredo|no\s+cofre|de\s+forma\s+segura|protegid[oa])\b", re.I)


def tirar_marca_segredo(mensagem: str) -> str | None:
    """
    A frase sem a marca de segredo, ou None se ela não pede segredo.
    "aprenda em segredo que X é Y" → "aprenda que X é Y";
    "segredo: X é Y" → "anote que X é Y".
    """
    m = _SEGREDO_INICIO.match(mensagem)
    if m:
        return f"anote que {mensagem[m.end():].strip()}"
    m = _EM_SEGREDO.search(mensagem)
    # Só logo depois do verbo de ensino: "aprenda em segredo que…", "guarde no cofre:".
    if m and len(mensagem[:m.start()].split()) == 1:
        return (mensagem[:m.start()] + mensagem[m.end():]).strip()
    return None


_PROTEGER = re.compile(r"^(?:por favor\s+)?(?P<v>protej\w*|protege|desprotej\w*|desprotege)\s+(?P<a>.+?)"
                       r"(?:\s+(?:no|do) cofre)?(?:\s+por favor)?$")
# "coloca a senha do banco no cofre", "tira do cofre a senha do wifi"
_NO_COFRE = re.compile(r"^(?:por favor\s+)?(?P<v>guard\w*|coloc\w*|bot\w*|tir\w*)\s+"
                       r"(?:(?:no|do|pro|para o) cofre\s+(?P<a1>.+?)|(?P<a2>.+?)\s+(?:no|do|pro|para o) cofre)"
                       r"(?:\s+por favor)?$")
_COFRE = re.compile(r"^(?:por favor\s+)?(?P<v>abr\w*|fech\w*|tranc\w*)\s+(?:o\s+)?cofre(?:\s+por favor)?$")


def pedido_cofre(mensagem: str) -> tuple[str, str | None] | None:
    """
    ("proteger"|"desproteger", assunto) para "proteja a senha do wifi",
    "tira o pin do cofre"; ("abrir"|"fechar", None) para "abre o cofre".
    O assunto `ULTIMO` vale "proteja isso" (o último ensino).
    """
    if "?" in mensagem:
        return None
    texto = normalizar(mensagem)
    m = _COFRE.match(texto)
    if m:
        return ("abrir" if m["v"].startswith("abr") else "fechar"), None
    m = _PROTEGER.match(texto)
    if m:
        assunto = m["a"]
    else:
        m = _NO_COFRE.match(texto)
        if not m:
            return None
        assunto = m["a1"] or m["a2"]
    acao = "desproteger" if m["v"].startswith(("desprot", "tir")) else "proteger"
    assunto = assunto.strip()
    return acao, (ULTIMO if assunto in _ISSO else assunto)


# Perguntas que costumam guardar algo que não deveria ficar exposto.
_PARECE_SENSIVEL = re.compile(r"\b(?:senha|senhas|pin|codigo|cartao|cvv|token|chave pix|cpf|rg|conta|agencia|"
                              r"login|acesso|segredo|alarme|cofre|frase de recuperacao)\b")


def parece_sensivel(pergunta: str | None) -> bool:
    return bool(pergunta) and bool(_PARECE_SENSIVEL.search(normalizar(pergunta)))


_DADO_PESSOAL = re.compile(r"^(?:qual (?:e |era )?|me (?:diz|diga|fala|passa|mostra) |sabe )(?:a |o |meu |minha )*"
                           r"(?:senha|pin|cpf|rg|cvv|login|agencia|numero (?:da conta|do cartao|do cpf|do rg))\b")


def pergunta_dado_pessoal(mensagem: str) -> bool:
    """"qual a senha do cartão?", "me passa o cpf da Ana": só a pessoa pode ter ensinado (2.31)."""
    return bool(_DADO_PESSOAL.match(normalizar(mensagem)))
