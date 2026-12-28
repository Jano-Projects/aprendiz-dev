"""
Perguntas de data sobre o que a pessoa ensinou (2.31): "o que vence esta semana?",
"tenho algo amanhã?", "quanto falta para a reunião?", "quantos anos minha filha tem?".

É uma parte da classe Assistente (core/assistente.py); as contas estão em
capacidades/agenda.py. Sem um fato com data que sirva, devolve None.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from aprendiz.capacidades import agenda, relato
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import lista_json
from aprendiz.memoria.cofre import protegido

DIAS_PROXIMOS = 30
_PEDE = re.compile(r"\b(?:tenho|tem|temos|vence|vencem|vencendo|cai|caem|agenda|compromissos?|marcad[oa]s?|pagar|acontece|programado)\b")
_PROXIMOS = re.compile(r"\b(?:proxim[oa]s (?:compromissos|contas|vencimentos|datas)|minha agenda|meus compromissos)\b")
_CONTAS = re.compile(r"\b(?:vence|vencem|vencendo|vencimentos?|contas?|pagar)\b")
# O que uma pergunta de agenda pode ter além do período. Outra palavra vira filtro ("tem REUNIÃO esta semana?").
_COMUNS = set("o a os as que e eu tenho tem temos ha vence vencem vencendo cai caem agenda compromisso compromissos marcado "
              "marcada marcados marcadas pagar acontece programado algo alguma algum algumas alguns coisa coisas conta "
              "contas para pra por de do da fazer meu minha meus minhas proximo proxima proximos proximas vencimentos datas "
              "qual quais sao mais ja no na me mostra mostre diz diga la voce sabe se vai ter".split())
_FALTA = re.compile(r"^(?:(?:quantos dias|quanto tempo|quanto) (?:ainda )?faltam?|faltam? (?:quantos dias|quanto tempo|quanto)|"
                    r"daqui a (?:quantos dias|quanto tempo)(?: (?:e|sera|vai ser|vence|tem))?) (?:para |pra |pro |ate )?(?P<x>.+)$")
_IDADE = re.compile(r"^(?:quantos anos (?:tem |faz |vai fazer |completa )?(?P<x>.*?)(?: (?:tem|faz|vai fazer|completa|tenho|vou fazer))?|"
                    r"(?:qual (?:e )?)?a? ?idade d?(?P<y>.+))$")


_CUMPRIMENTO = re.compile(r"^\s*(?:oi|ol[áa]|bom dia|boa tarde|boa noite|opa|e a[íi])\s*[,!.]+\s*(?=\S)", re.I)


class AgendaMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def hoje(self) -> date:
        """O dia de hoje neste computador (os testes trocam)."""
        return date.today()

    def _agenda(self, mensagem: str, contexto: dict[str, Any], etapas: Any) -> tuple[str, str, list] | None:
        """A mensagem é uma pergunta de data sobre os fatos do dono? None se não."""
        datados = []
        for c in self._fatos_do_dono():
            quando = None if protegido(c["conteudo"]) else agenda.ler(c["conteudo"], self._contado_em(c))
            if quando:
                datados.append((c, quando))
        if not datados:
            return None
        mensagem = _CUMPRIMENTO.sub("", mensagem)      # "bom dia, o que tenho hoje?"
        # "a conta de luz vence dia 12?" confere e "tenho prova amanhã" conta: nenhuma das duas pede a agenda.
        lido = relato.ler(mensagem.strip().rstrip("?"))
        if lido and (lido.sujeito or "?" not in mensagem):
            return None
        normal = normalizar(mensagem)
        return (self._quanto_falta(normal, datados, etapas) or self._que_idade(normal, datados, etapas)
                or self._no_periodo(mensagem, normal, datados, contexto, etapas))

    @staticmethod
    def _contado_em(c: dict[str, Any]) -> date:
        """O dia (deste computador) em que o fato foi ensinado: "a reunião é dia 14" conta a partir dele."""
        return datetime.fromisoformat(c["atualizado_em"]).astimezone().date()

    def _sobre(self, assunto: str, datados: list) -> list:
        """Os fatos com todas as palavras do assunto."""
        alvo = set(self.linguagem.processar(assunto).radicais)
        return [(c, q) for c, q in datados if alvo and alvo <= set((c.get("texto_busca") or "").split())]

    # ------------------------------------------------------------------ o que cai em…
    def _no_periodo(self, mensagem: str, normal: str, datados: list, contexto: dict[str, Any],
                    etapas: Any) -> tuple[str, str, list] | None:
        hoje = self.hoje()
        periodo = agenda.periodo(mensagem, hoje)
        anterior = ((contexto.get("resposta") or {}).get("meta") or {}).get("agenda")
        if periodo is None:
            if not _PROXIMOS.search(normal):
                return None
            periodo = agenda.Periodo(f"nos próximos {DIAS_PROXIMOS} dias", hoje, hoje + timedelta(days=DIAS_PROXIMOS), normal)
        continua = bool(anterior) and periodo.resto in ("e", "")      # "e amanhã?"
        if not continua and not _PEDE.search(periodo.resto):
            return None
        so_contas = anterior["contas"] if continua else bool(_CONTAS.search(periodo.resto))
        filtro = " ".join(p for p in periodo.resto.split() if p not in _COMUNS)
        if filtro:
            datados = self._sobre(filtro, datados)
            if not datados:
                return None
        if so_contas:
            datados = [(c, q) for c, q in datados if q.vence]
        longo = (periodo.fim - periodo.inicio).days >= 27 or periodo.nome.startswith(("em ", "no mês", "neste mês"))
        achados = sorted(((q.no_periodo(periodo.inicio, periodo.fim), c, q) for c, q in datados
                          if q.dia or q.semana or longo), key=lambda t: (t[0] or date.max, not t[2].dia))
        achados = [t for t in achados if t[0]]
        etapas.marcar("Agenda", {"período": periodo.nome, "de": f"{periodo.inicio:%d/%m/%Y}", "até": f"{periodo.fim:%d/%m/%Y}",
                                 "encontrou": len(achados)})
        etapas.meta["agenda"] = {"contas": so_contas}
        um_dia = periodo.inicio == periodo.fim
        quando = periodo.nome + (f" ({agenda.por_extenso(periodo.inicio, hoje)})" if um_dia else "")
        if not achados:
            texto = f"Do que você me ensinou, não tem nada {'para vencer ' if so_contas else ''}{quando}."
            depois = sorted((d, i, c) for i, (c, q) in enumerate(datados) if (q.dia or q.semana) and (
                d := q.no_periodo(periodo.fim + timedelta(days=1), periodo.fim + timedelta(days=DIAS_PROXIMOS))))
            if depois:
                d, _, c = depois[0]
                return (f"{texto}\n\nDepois disso, o primeiro é **{agenda.por_extenso(d, hoje)}**: {c['conteudo']}",
                        "conhecimento", [self._fonte(c)])
            return texto, "conhecimento", []
        linhas = []
        for d, c, q in achados:
            dia = "" if um_dia else f"**{agenda.por_extenso(d, hoje) if q.dia or q.semana else agenda.MESES[d.month - 1]}:** "
            anos = f" (aniversário: faz {agenda.idade(q.nascimento, d)} anos)" if q.nascimento else ""
            linhas.append(f"- {dia}{c['conteudo']}{anos}")
        cabeca = f"{quando[:1].upper()}{quando[1:]}, do que você me ensinou:"
        return f"{cabeca}\n\n" + "\n".join(linhas), "conhecimento", [self._fonte(c) for _, c, _ in achados]

    # ------------------------------------------------------------------ quanto falta, idade
    def _quanto_falta(self, normal: str, datados: list, etapas: Any) -> tuple[str, str, list] | None:
        m = _FALTA.match(normal)
        if not m:
            return None
        hoje = self.hoje()
        achados = sorted((d, i, c, q) for i, (c, q) in enumerate(self._sobre(m["x"], datados))
                         if (d := q.no_periodo(hoje, hoje + timedelta(days=366 * 5))))
        if not achados:
            return self._ja_passou(m["x"], datados, hoje)
        d, _, c, q = achados[0]
        dias = (d - hoje).days
        etapas.marcar("Agenda", {"quanto falta": self._titulo(c), "dias": dias})
        if not q.dia and not q.semana:
            texto = f"Só sei o mês: **{agenda.MESES[d.month - 1]}**."
        elif dias == 0:
            texto = "É **hoje**."
        else:
            texto = (f"{'Falta **1 dia**' if dias == 1 else f'Faltam **{dias} dias**'}: "
                     f"é {'amanhã, ' if dias == 1 else ''}{agenda.por_extenso(d, hoje)}.")
        return f"{texto}\n\n{c['conteudo']}", "conhecimento", [self._fonte(c)]

    def _ja_passou(self, assunto: str, datados: list, hoje: date) -> tuple[str, str, list] | None:
        for c, q in self._sobre(assunto, datados):
            d = q.no_periodo(hoje - timedelta(days=366), hoje)
            if d:
                return f"Já passou: foi {agenda.por_extenso(d, hoje)}.\n\n{c['conteudo']}", "conhecimento", [self._fonte(c)]
        return None

    def _que_idade(self, normal: str, datados: list, etapas: Any) -> tuple[str, str, list] | None:
        m = _IDADE.match(normal)
        if not m:
            return None
        quem = re.sub(r"^[oa]s? ", "", (m["x"] or m["y"] or "").strip())
        nascidos = [(c, q) for c, q in datados if q.nascimento]
        if quem in ("", "eu"):
            achados = [(c, q) for c, q in nascidos if re.match(r"(?:eu )?nasci\b", normalizar(c["conteudo"]))]
        else:
            achados = [(c, q) for c, q in self._sobre(quem, nascidos) if lista_json(c, "variacoes")]
        if not achados and quem not in ("", "eu"):     # sei o dia, mas não o ano
            sem_ano = [c for c, q in self._sobre(f"aniversário {quem}", datados) if q.dia and q.mes and not q.vence]
            if len(sem_ano) == 1:
                return (f"Isso eu não sei: falta o ano. O que eu tenho guardado é: {sem_ano[0]['conteudo']}",
                        "conhecimento", [self._fonte(sem_ano[0])])
        if len(achados) != 1:
            return None
        (c, q), hoje = achados[0], self.hoje()
        faz = q.no_periodo(hoje, hoje + timedelta(days=366))
        agora = agenda.idade(q.nascimento, hoje)
        if agora < 0 or faz is None:
            return None
        etapas.marcar("Agenda", {"idade": self._titulo(c), "anos": agora})
        proxima = "faz hoje!" if faz == hoje else f"faz {agora + 1} anos em {faz:%d/%m/%Y}"
        return f"**{agora} ano{'s' if agora != 1 else ''}** ({proxima}).\n\n{c['conteudo']}", "conhecimento", [self._fonte(c)]
