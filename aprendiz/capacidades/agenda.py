"""
Datas do que a pessoa ensinou (2.31): "a conta de luz vence dia 10" cai todo dia 10;
"a reunião é dia 14", só no próximo; "minha mãe faz aniversário em 12 de maio", todo ano.

Só lê e calcula (sem banco e sem relógio: o dia de hoje vem de fora). Quem conversa é o
core/assistente_agenda.py.
"""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from aprendiz.linguagem.normalizador import remover_acentos

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_MESES = tuple(remover_acentos(m) for m in MESES)
_SEMANA = tuple(remover_acentos(s) for s in SEMANA)
_M, _S = "|".join(_MESES), "|".join(_SEMANA)

_DATA = re.compile(rf"\b(\d{{1,2}}|primeiro)[ºo°]?\s+de\s+({_M})(?:\s+(?:de|do)\s+(\d{{4}}))?\b")
_BARRA = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
_DIA = re.compile(r"\bdia\s+(\d{1,2}|primeiro)\b")
_MES = re.compile(rf"\b(?:em|de|ate)\s+({_M})(?:\s+(?:de|do)\s+(\d{{4}}))?\b")
_DIA_SEMANA = re.compile(rf"\b(?P<antes>n[ao]s?|aos|as|tod[ao]s?(?:\s+[ao]s?)?|de|e|,)\s*(?P<s>{_S})s?(?:-feiras?)?\b(?!\s+via)")
_RELATIVO = re.compile(r"\b(depois de amanh[ãa]|amanh[ãa]|hoje|ontem)\b(?!\s+em\s+dia)", re.I)
_DESLOCA = {"depois de amanha": 2, "amanha": 1, "hoje": 0, "ontem": -1}
_ANIVERSARIO = re.compile(r"\b(?:aniversario|nasceu|nasceram|nasci)\b")
_VENCE = re.compile(r"\bvencem?\b|\bvencimento\b")
_JA_FOI = re.compile(r"^(?:eu\s+)?(?:comprei|vendi|paguei|recebi|troquei|emprestei|guardei|deixei|contratei|estacionei)\b")
_FUNCIONA = re.compile(r"\b(?:abrem?|fecham?|atendem?|funcionam?)\b")   # horário de loja não é compromisso
_SEMPRE = re.compile(r"\b(?:passam?|vem|vao|vai|tod[ao]s?|cada|comecam?|termina)\b")


@dataclass
class Quando:
    """Quando um fato acontece. Sem `dia` e sem `semana`, só se sabe o mês."""
    dia: int | None = None
    mes: int | None = None
    ano: int | None = None
    semana: tuple[int, ...] = ()
    repete: bool = False
    desde: date | None = None       # o que não se repete vale para a 1ª vez depois deste dia
    nascimento: date | None = None
    vence: bool = False

    def no_periodo(self, inicio: date, fim: date) -> date | None:
        """O primeiro dia do período em que acontece, ou None. Só o mês: o dia 1 dele."""
        if not self.repete and self.desde:
            unica = self._primeira(self.desde, self.desde + timedelta(days=366 * 5))
            return unica if unica and inicio <= unica <= fim else None
        return self._primeira(inicio, fim)

    def _primeira(self, inicio: date, fim: date) -> date | None:
        if self.semana:
            for i in range(min((fim - inicio).days, 6) + 1):
                if (inicio + timedelta(days=i)).weekday() in self.semana:
                    return inicio + timedelta(days=i)
            return None
        ano, mes = inicio.year, inicio.month
        while (ano, mes) <= (fim.year, fim.month):
            if (self.mes in (None, mes)) and (self.ano in (None, ano)):
                # "vence dia 31" cai no último dia dos meses mais curtos.
                # Um compromisso único no dia 31 espera um mês que tenha 31.
                ultimo = monthrange(ano, mes)[1]
                achado = date(ano, mes, min(self.dia or 1, ultimo))
                if not self.repete and (self.dia or 1) > ultimo:
                    pass
                elif inicio <= achado <= fim or not self.dia and achado <= fim and (ano, mes) == (inicio.year, inicio.month):
                    return achado
            ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
        return None


def _numero(texto: str) -> int:
    return 1 if texto == "primeiro" else int(texto)


def ler(frase: str, contado_em: date) -> Quando | None:
    """Quando acontece o que a frase conta, ou None se ela não tem data (ou já é passado)."""
    texto = remover_acentos(" ".join(frase.lower().split()))
    if _JA_FOI.match(texto) or _FUNCIONA.search(texto):
        return None
    aniversario, vence = bool(_ANIVERSARIO.search(texto)), bool(_VENCE.search(texto))
    m = _DATA.search(texto) or _BARRA.search(texto)
    if m:
        dia, ano = _numero(m[1]), int(m[3]) if m[3] else None
        mes = _MESES.index(m[2]) + 1 if m[2] in _MESES else int(m[2])
        ano = ano + 2000 if ano is not None and ano < 100 else ano
        if not 1 <= mes <= 12 or not 1 <= dia <= monthrange(ano or 2024, mes)[1]:
            return None
        if aniversario:
            return Quando(dia, mes, repete=True, nascimento=date(ano, mes, dia) if ano else None)
        return Quando(dia, mes, ano, repete=vence and ano is None, desde=None if ano else contado_em, vence=vence)
    m = _RELATIVO.search(texto)
    if m:
        d = contado_em + timedelta(days=_DESLOCA[remover_acentos(m[1])])
        return Quando(d.day, d.month, d.year, vence=vence)
    m = _DIA.search(texto)
    if m and 1 <= _numero(m[1]) <= 31:
        return Quando(_numero(m[1]), repete=vence or bool(_SEMPRE.search(texto)), desde=contado_em, vence=vence)
    achados = list(_DIA_SEMANA.finditer(texto))
    if achados:
        sempre = bool(_SEMPRE.search(texto)) or any(a["antes"] in ("as", "aos", "nas", "nos") for a in achados)
        return Quando(semana=tuple(_SEMANA.index(a["s"]) for a in achados), repete=sempre, desde=contado_em, vence=vence)
    m = _MES.search(texto)
    if m and (aniversario or vence or m[2]):
        return Quando(mes=_MESES.index(m[1]) + 1, ano=int(m[2]) if m[2] else None, repete=True, vence=vence)
    return None


def fixar(frase: str, hoje: date) -> str:
    """ "a entrevista é amanhã às 14h" → "a entrevista é dia 29 de dezembro de 2026 às 14h": amanhã isso muda."""
    def trocar(m: re.Match) -> str:
        d = hoje + timedelta(days=_DESLOCA[remover_acentos(m[1].lower())])
        return f"dia {d.day} de {MESES[d.month - 1]} de {d.year}"
    return frase if _DATA.search(remover_acentos(frase.lower())) else _RELATIVO.sub(trocar, frase, count=1)


# ------------------------------------------------------------------ PERÍODO
@dataclass
class Periodo:
    nome: str
    inicio: date
    fim: date
    resto: str = ""      # a pergunta sem o período


def _proximo(hoje: date, **campos) -> date | None:
    return Quando(repete=True, **campos).no_periodo(hoje, hoje + timedelta(days=366 * 4 + 1))


def periodo(pergunta: str, hoje: date) -> Periodo | None:
    """O período de que a pergunta fala: "amanhã", "esta semana", "dia 14", "em janeiro"…"""
    texto = " ".join(re.sub(r"[?!.,]", " ", remover_acentos(pergunta.lower())).split())
    domingo = hoje + timedelta(days=6 - hoje.weekday())
    fim_mes = hoje.replace(day=monthrange(hoje.year, hoje.month)[1])
    seguinte = fim_mes + timedelta(days=1)
    sabado = hoje if hoje.weekday() == 6 else domingo - timedelta(days=1)
    fixos = [
        (r"depois de amanha", "depois de amanhã", hoje + timedelta(days=2), hoje + timedelta(days=2)),
        (r"amanha", "amanhã", hoje + timedelta(days=1), hoje + timedelta(days=1)),
        (r"hoje(?! em dia)", "hoje", hoje, hoje),
        (r"(?:n[oe]ss?t?e |[no]o |d[oe] )?(?:fim|final) de semana", "no fim de semana", sabado, domingo),
        (r"(?:na |da )?(?:semana que vem|proxima semana)", "na semana que vem", domingo + timedelta(days=1),
         domingo + timedelta(days=7)),
        (r"(?:n?essa|n?esta|na|da) semana", "nesta semana", hoje, domingo),
        (r"(?:no |do )?(?:mes que vem|proximo mes)", "no mês que vem", seguinte,
         seguinte.replace(day=monthrange(seguinte.year, seguinte.month)[1])),
        (r"(?:n?esse|n?este|no|do) mes", "neste mês", hoje, fim_mes),
    ]
    for padrao, nome, inicio, fim in fixos:
        m = re.search(rf"\b(?:para |pra )?{padrao}\b", texto)
        if m:
            return Periodo(nome, inicio, fim, _sem(texto, m))
    m = re.search(r"\b(?:n?os )?proximos (\d{1,3}) dias\b", texto)
    if m:
        return Periodo(f"nos próximos {int(m[1])} dias", hoje, hoje + timedelta(days=int(m[1])), _sem(texto, m))
    m = _DATA.search(texto)
    if m:
        d = _proximo(hoje, dia=_numero(m[1]), mes=_MESES.index(m[2]) + 1, ano=int(m[3]) if m[3] else None)
        return Periodo(f"em {m[1]} de {MESES[_MESES.index(m[2])]}", d, d, _sem(texto, m)) if d else None
    m = re.search(r"\b(?:n?o |para |pra )?dia (\d{1,2}|primeiro)\b", texto)
    if m and 1 <= _numero(m[1]) <= 31:
        d = next(d for d in (hoje + timedelta(days=i) for i in range(63)) if d.day == _numero(m[1]))
        return Periodo(f"no dia {_numero(m[1])}", d, d, _sem(texto, m))
    m = re.search(rf"(?:^e|\b(?:n[ao]|para|pra|est[ae]|ess[ae]|proxim[ao]))\s+(?:proxim[ao]\s+)?({_S})(?:-feira| feira)?\b", texto)
    if m:
        i = _SEMANA.index(m[1])
        d = _proximo(hoje, semana=(i,))
        return Periodo(f"{'no' if i > 4 else 'na'} {SEMANA[i]}", d, d, _sem(texto, m))
    m = _MES.search(texto)
    if m:
        d = _proximo(hoje, mes=_MESES.index(m[1]) + 1, ano=int(m[2]) if m[2] else None)
        if d:
            inicio = max(d, hoje)
            return Periodo(f"em {MESES[d.month - 1]}", inicio, d.replace(day=monthrange(d.year, d.month)[1]),
                           _sem(texto, m))
    return None


def _sem(texto: str, m: re.Match) -> str:
    return " ".join(f"{texto[:m.start()]} {texto[m.end():]}".split())


# ------------------------------------------------------------------ DIZER
def por_extenso(d: date, hoje: date) -> str:
    """"terça, 29/12"; com o ano, se não for o de agora."""
    return f"{SEMANA[d.weekday()]}, {d:%d/%m}" + (f"/{d.year}" if d.year != hoje.year else "")


def idade(nascimento: date, em: date) -> int:
    return em.year - nascimento.year - ((em.month, em.day) < (nascimento.month, nascimento.day))
