"""
Conversa sobre o que a pessoa ensinou (2.31): continuar ("e a de água?"), falar de
alguém por "ela", conferir ("vence dia 12?"), corrigir ("na verdade é dia 22"), dizer
que mudou ("não está mais na oficina") e pedir tudo ("o que você sabe sobre mim?").

É uma parte da classe Assistente (core/assistente.py). Só olha os fatos do dono: se
não houver um que sirva, devolve None e a mensagem segue o caminho de sempre.
"""

from __future__ import annotations

import re
from typing import Any

from aprendiz.capacidades import perguntas, relato
from aprendiz.linguagem.escrita import por_extenso
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import lista_json
from aprendiz.memoria.cofre import protegido

MAX_LISTA = 12
_DONO = r"(?:meu|minha|meus|minhas|nosso|nossa|nossos|nossas)"
_SOBRE_MIM = re.compile(r"^(?:me (?:diz|diga|conta|fala|mostra) )?(?:o que|tudo (?:o )?que) (?:voce |vc |tu )?(?:ja |tudo )?"
                        r"(?:(?:sabe|guardou|lembra|aprendeu) (?:sobre|de) mim|eu (?:ja )?te (?:ensinei|contei))$")
_TUDO = re.compile(rf"^(?:(?:o que|tudo (?:o )?que) (?:voce |vc )?(?:ja )?(?:sabe|lembra|tem)|me (?:fala|fale|conta|conte|diz|diga)(?: tudo)?|"
                   rf"tudo) (?:sobre|de|do|da|dos|das) (?:o |a |os |as )?(?P<x>{_DONO} .+)$")
_CONTINUA = re.compile(rf"^e\s+(?:quanto\s+[aà]o?\s+|sobre\s+)?(?P<x>(?:(?:o|a|os|as)\s+|{_DONO}\s+).+)$", re.I)
_DUAS = re.compile(rf"^(?P<um>.+?)\s+(?P<dois>e\s+(?:o|a|os|as|{_DONO})\s+.+)$", re.I)
_PRONOME = re.compile(r"\b(?P<de>d)?(?:ela|ele)s?\b", re.I)
_CITADO = re.compile(rf"\b{_DONO}\s+[^\W\d]+", re.I)
_CORRIGE = re.compile(
    r"^(?:(?P<nao>n[ãa]o|errado|errou)[\s,.!:]+)?(?:(?P<agora>na\s+verdade|agora|corrigindo)[\s,:]+)?"
    r"(?:(?P<mudou>mudou|passou|trocou|subiu|aumentou|baixou)\s+)?(?:é|são|fica|vence|custa|para|pra)\s+(?P<v>\S.*)$", re.I)
_NAO_E_VALOR = re.compile(r"^(?:isso|esse|essa|outr[oa]|sobre|que|o que|assim|bem|muito|mais|para|pra)\b")
_NAO_MAIS = re.compile(r"^(?P<s>.*?)\s*\bn[ãa]o\s+(?P<v>\S+(?:\s+(?:chama|alergia))?)\s+mais\b\s*(?P<r>.*)$", re.I)
_QUEM = re.compile(r"^quem (?:e|sao) (?:o |a |os |as )?(?P<x>.+)$")
# Só um valor é verdade de cada vez: "vence dia 10" nega "vence dia 12". Já "tem alergia a leite" não nega amendoim.
_UM_VALOR = re.compile(r"^(?:vence|se chama|mora|custa|abre|fecha|trabalha|estuda|fica|esta|comeca|termina|nasceu|moro|"
                       r"trabalho|estudo|nasci|calco)")


class PessoalMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def _conversa_pessoal(self, mensagem: str, contexto: dict[str, Any], busca: str, resposta: str,
                          etapas: Any) -> tuple[str, str, list] | None:
        """A mensagem conversa sobre o que o dono ensinou? None se não, ou se nada guardado serve."""
        fatos = self._fatos_do_dono()
        if not fatos:
            return None
        original, mensagem = mensagem, por_extenso(mensagem)     # "qd vence a luz" (2.31)
        frase = " ".join(mensagem.split()).rstrip(" ?!.")
        ultimo = self._ultimo_fato(contexto)
        if ultimo:
            respondido = self._corrigir_ultimo(original, frase, ultimo, etapas)
            if respondido:
                return respondido
        respondido = (self._agenda(mensagem, contexto, etapas) or self._deixou_de_ser(mensagem, frase, etapas)
                      or self._conferir(mensagem, frase, etapas)
                      or self._tudo_que_sei(frase, fatos, etapas) or self._quem_e(frase, fatos, etapas)
                      or self._duas_coisas(frase, busca, etapas))
        if respondido:
            return respondido
        entendida = self._continuar_fato(frase, ultimo) if ultimo else None
        quem = None
        if not entendida:
            entendida, quem = self._trocar_pronome(frase, ultimo)
        if not entendida and mensagem != original:
            achados = self._fatos_da_pergunta(frase)
            if achados:
                etapas.marcar("Conversa pessoal", {"por extenso": frase})
                return self._visivel(achados[0]), "conhecimento", [self._fonte(achados[0])]
            if self._sabe_responder(frase, busca):
                return self._pipeline(mensagem, busca, resposta, etapas, None, 1)
        if not entendida:
            return None
        if quem and not self._sabe_responder(entendida, busca):
            # "ele funciona offline?" depois da conta de luz não é sobre ela; "onde ela
            # trabalha?" depois da filha é, e a resposta honesta é que falta ensinar.
            if not _CITADO.match(quem):
                return None
            etapas.marcar("Conversa pessoal", {"entendida": entendida, "encontrou": 0})
            return (f"*Entendi: “{entendida}”.*\n\nIsso você ainda não me ensinou sobre **{quem}**."), "desconhecido", []
        etapas.marcar("Conversa pessoal", {"entendida": entendida})
        etapas.meta["entendida"] = entendida
        achados = self._fatos_da_pergunta(entendida)
        if achados:
            texto, tipo, fontes = achados[0]["conteudo"], "conhecimento", [self._fonte(achados[0])]
        else:
            texto, tipo, fontes = self._pipeline(f"{entendida}?", busca, resposta, etapas, None, 1)
        return f"*Entendi: “{entendida}”.*\n\n{texto}", tipo, fontes

    # ------------------------------------------------------------------ os fatos
    def _fatos_do_dono(self) -> list[dict[str, Any]]:
        """O que a pessoa ensinou (sem arquivos importados). Refeito quando a base muda."""
        if getattr(self, "_fatos_versao", None) != self.banco.versao_conhecimento:
            self._fatos = [c for c in self.banco.todos_conhecimentos()
                           if not c.get("addon_id") and c.get("tipo") != "trecho"]
            self._fatos_versao = self.banco.versao_conhecimento
        return self._fatos

    def _fatos_da_pergunta(self, principal: str) -> list[dict[str, Any]]:
        """Os fatos com esta pergunta principal (capacidades/perguntas.py)."""
        def sem_dono(texto: str) -> str:   # "meu passaporte" = "o passaporte"
            return re.sub(rf"\b(?:(?:n|d)?[oa]s?|{_DONO})\s+", "", normalizar(texto))

        com = [(c, p[0]) for c in self._fatos_do_dono() if (p := lista_json(c, "variacoes")[:1])]
        return ([c for c, p in com if normalizar(p) == normalizar(principal)]
                or [c for c, p in com if sem_dono(p) == sem_dono(principal)])

    def _fatos_da_frase(self, frase: str) -> list[dict[str, Any]]:
        """Os fatos que respondem à mesma pergunta que esta frase."""
        principal = perguntas.gerar(frase)[:1]
        if not principal:
            return []
        achados = self._fatos_da_pergunta(principal[0])
        lido = relato.ler(frase)
        if achados or lido is None or not lido.sujeito:
            return achados
        # "a luz vence dia 12?" fala da conta de luz, se só ela serve.
        alvo = set(self.linguagem.processar(lido.sujeito).radicais)
        for c in self._fatos_do_dono():
            outro = None if protegido(c["conteudo"]) else relato.ler(c["conteudo"])
            if outro and alvo and normalizar(outro.verbo) == normalizar(lido.verbo) \
                    and alvo <= set(self.linguagem.processar(outro.sujeito, corrigir=False).radicais):
                achados.append(c)
        return achados if len(achados) == 1 else []

    def _ultimo_fato(self, contexto: dict[str, Any]) -> dict[str, Any] | None:
        """O fato do dono em que a resposta anterior se baseou."""
        meta = (contexto.get("resposta") or {}).get("meta") or {}
        if meta.get("tipo") not in ("conhecimento", "ensino") or not meta.get("fontes"):
            return None
        c = self.banco.obter_conhecimento(meta["fontes"][0]["id"])
        return c if c and not c.get("addon_id") and c.get("tipo") != "trecho" else None

    # ------------------------------------------------------------------ mudar
    def _corrigir_ultimo(self, original: str, frase: str, ultimo: dict[str, Any],
                         etapas: Any) -> tuple[str, str, list] | None:
        """ "na verdade é dia 22", "mudou para 109 reais": oferece trocar o valor do último fato."""
        m = _CORRIGE.match(frase)
        if not m or "?" in original or not (m["nao"] or m["agora"] or m["mudou"]):
            return None
        valor = m["v"].strip()
        if protegido(ultimo["conteudo"]):
            self._guardar_segredo_digitado(original, valor)
            return (f"**{self._titulo(ultimo)}** está no cofre 🔒. Para trocar, escreva "
                    f"`a partir de agora {ultimo['pergunta']} é …`."), "relato", []
        lido = relato.ler(ultimo["conteudo"])
        if lido is None or not lido.sujeito or _NAO_E_VALOR.match(normalizar(valor)) or len(valor.split()) > 10 \
                or any(ch.isdigit() for ch in lido.valor) and not any(ch.isdigit() for ch in valor):
            return None
        if re.fullmatch(r"\d[\d.,]*", valor) and re.search(r"\breais\b", lido.valor):
            valor += " reais"
        nova = f"{lido.sujeito[:1].lower()}{lido.sujeito[1:]} {lido.verbo.strip()} {valor}"
        etapas.marcar("Conversa pessoal", {"corrige": self._titulo(ultimo), "por": valor})
        etapas.meta["guardar"] = {"frase": nova, "troca": True, "id": ultimo["id"]}
        return (f"Eu tenho guardado: {ultimo['conteudo']}\n\nQuer que eu troque por *{nova}*? "
                "Responda **sim** ou **não**."), "relato", []

    def _deixou_de_ser(self, mensagem: str, frase: str, etapas: Any) -> tuple[str, str, list] | None:
        """ "minha moto não está mais na oficina": o guardado ficou velho; oferece esquecer."""
        m = _NAO_MAIS.match(frase)
        if not m or "?" in mensagem:
            return None
        achados = [c for c in self._fatos_da_frase(f"{m['s']} {m['v']} {m['r'] or 'no lugar'}".strip())
                   if not protegido(c["conteudo"])]
        if len(achados) != 1:
            return None
        c = achados[0]
        etapas.marcar("Conversa pessoal", {"deixou de ser": self._titulo(c)})
        etapas.meta["memoria"] = {"pendente": {"acao": "esquecer", "ids": [c["id"]]}}
        return (f"Eu tenho guardado: {c['conteudo']}\n\nQuer que eu esqueça isso? Responda **sim** ou **não**. "
                "Se souber como ficou, é só me contar."), "esquecer", [self._fonte(c)]

    # ------------------------------------------------------------------ conferir
    def _conferir(self, mensagem: str, frase: str, etapas: Any) -> tuple[str, str, list] | None:
        """ "a conta de luz vence dia 12?": compara com o que está guardado e diz sim ou não."""
        if not mensagem.rstrip().endswith("?"):
            return None
        lido = relato.ler(frase)
        if lido is None or not lido.valor:
            return None
        achados = [c for c in self._fatos_da_frase(frase) if not protegido(c["conteudo"])]
        if not achados:
            return None
        verbo = normalizar(lido.verbo or re.sub(r"^eu\s+", "", frase, flags=re.I))
        certo = [c for c in achados if self._mesmo_valor(lido, c) == "sim"]
        if certo:
            veredito, c = "Sim.", certo[0]
        elif len(achados) == 1 and _UM_VALOR.match(verbo) and self._mesmo_valor(lido, achados[0]) == "nao":
            veredito, c = "Não é o que eu tenho guardado.", achados[0]
        else:
            veredito, c = "Isso eu não sei dizer. O que eu tenho guardado é:", achados[0]
        etapas.marcar("Conversa pessoal", {"confere": self._titulo(c), "veredito": veredito})
        return f"**{veredito}** {c['conteudo']}", "conhecimento", [self._fonte(c)]

    def _mesmo_valor(self, perguntado: relato.Relato, fato: dict[str, Any]) -> str:
        """
        "sim": tudo o que foi perguntado está no fato. "nao": nada bate ("dia 12" e
        "dia 10"; "Londrina" e "Curitiba"). "talvez": bate em parte, ou escrito de outro
        jeito ("dia dez"): aí ele não afirma nenhum dos dois.
        """
        lido = relato.ler(fato["conteudo"])
        if lido is None:
            return "talvez"
        de_que = set(normalizar(f"{perguntado.sujeito} {perguntado.verbo}").split())

        def partes(texto: str) -> tuple[set[str], set[str]]:
            texto = re.sub(r"\b(\d{1,2})[h:]00\b", r"\1h", texto)   # 08:00 = 8h
            palavras = re.findall(r"\d+|[a-z]+", normalizar(texto))
            numeros = {str(int(p)) for p in palavras if p.isdigit()}
            return numeros, {p for p in palavras if not p.isdigit() and len(p) > 1
                             and p not in self.linguagem.stopwords and p not in de_que} - {"eu", "dia"}

        (n1, p1), (n2, p2) = partes(perguntado.valor), partes(lido.valor)
        if not perguntado.sujeito:      # na 1ª pessoa, o valor é a frase toda: o verbo não conta
            comum = normalizar(re.sub(r"^eu\s+", "", perguntado.valor, flags=re.I)).split()[0]
            p1, p2 = p1 - {comum}, p2 - {comum}
        if (n1 or p1) and n1 <= n2 and p1 <= p2:
            return "sim"
        if n1 and n2:
            return "talvez" if n1 & n2 else "nao"
        return "nao" if not n1 and not n2 and p1 and p2 and not p1 & p2 else "talvez"

    # ------------------------------------------------------------------ listar
    def _tudo_que_sei(self, frase: str, fatos: list[dict[str, Any]], etapas: Any) -> tuple[str, str, list] | None:
        """ "o que você sabe sobre mim?", "tudo sobre minha filha", "quais contas vencem?" """
        normal = normalizar(frase)
        m = _TUDO.match(normal)
        if _SOBRE_MIM.match(normal):
            achados, cabeca = list(fatos), "Isto é o que você me ensinou:"
        elif m or normal.startswith("quais "):
            alvo = set(self.linguagem.processar(m["x"] if m else frase).radicais)
            achados = [c for c in fatos if alvo and alvo <= set(self.linguagem.processar(
                f"{c.get('pergunta') or ''} {'' if protegido(c['conteudo']) else c['conteudo']}",
                corrigir=False).radicais)]
            if len(achados) < (1 if m else 2):
                return None
            cabeca = f"Sobre **{frase[-len(m['x']):] if m else frase}**, você me ensinou:"
        else:
            return None
        etapas.marcar("Conversa pessoal", {"lista": len(achados)})
        linhas = "\n".join(f"- {c['pergunta']} 🔒" if protegido(c["conteudo"]) else f"- {c['conteudo']}"
                           for c in achados[:MAX_LISTA])
        resto = len(achados) - MAX_LISTA
        rodape = f"\n\n*E mais {resto}: veja todos em Base de conhecimento.*" if resto > 0 else ""
        return f"{cabeca}\n\n{linhas}{rodape}", "conhecimento", [self._fonte(c) for c in achados[:MAX_LISTA]]

    def _quem_e(self, frase: str, fatos: list[dict[str, Any]], etapas: Any) -> tuple[str, str, list] | None:
        """ "quem é Bia?" com "minha filha se chama Bia"."""
        m = _QUEM.match(normalizar(frase))
        if not m:
            return None
        for c in fatos:
            lido = None if protegido(c["conteudo"]) else relato.ler(c["conteudo"])
            if lido and normalizar(lido.verbo).startswith("se chama") and m["x"] in (
                    normalizar(lido.valor), normalizar(lido.valor).split()[0]):
                etapas.marcar("Conversa pessoal", {"quem é": m["x"]})
                return c["conteudo"], "conhecimento", [self._fonte(c)]
        return None

    # ------------------------------------------------------------------ continuar
    def _continuar_fato(self, frase: str, ultimo: dict[str, Any]) -> str | None:
        """ "e a de água?" depois de "a conta de luz vence dia 10" → "quando vence a conta de água"."""
        m = _CONTINUA.match(frase)
        if not m or len(frase.split()) > 7 or protegido(ultimo["conteudo"]) \
                or re.match(r"e\s+(?:o|a)\s+(?:que|qual)\b", frase, re.I):
            return None
        return perguntas.para_outra(ultimo["conteudo"], m["x"])

    def _sabe_responder(self, pergunta: str, busca: str) -> bool:
        """Um fato do dono tem todas as palavras da pergunta?"""
        consulta = self.linguagem.processar(pergunta)
        _, aceitos, _ = self.buscar(consulta, busca)
        return bool(aceitos) and not aceitos[0].conhecimento.get("addon_id") and \
            set(consulta.radicais) <= set((aceitos[0].conhecimento.get("texto_busca") or "").split())

    def _trocar_pronome(self, frase: str, ultimo: dict[str, Any] | None) -> tuple[str | None, str | None]:
        """ "onde ela estuda?" → "onde minha filha estuda": quem foi citado na frase ou no último fato.
        O segundo valor é quem, se veio do último fato: aí ainda é preciso conferir se a pergunta é dele."""
        m = _PRONOME.search(frase)
        if not m:
            return None, None
        citados = [c for c in _CITADO.finditer(frase) if c.start() < m.start()]
        if citados:
            quem = citados[-1][0]
        else:
            lido = relato.ler(ultimo["conteudo"]) if ultimo and not protegido(ultimo["conteudo"]) else None
            if lido is None or not lido.sujeito:
                return None, None
            quem = lido.sujeito[:1].lower() + lido.sujeito[1:]
        nova = _PRONOME.sub(lambda p: perguntas.de(quem) if p["de"] else quem, frase)
        return re.sub(r"^e\s+", "", nova, flags=re.I), None if citados else quem

    def _duas_coisas(self, frase: str, busca: str, etapas: Any) -> tuple[str, str, list] | None:
        """ "quando vence a conta de luz e a de água?": a mesma pergunta para duas coisas."""
        m = _DUAS.match(frase)
        if not m:
            return None
        _, aceitos, _ = self.buscar(self.linguagem.processar(m["um"]), busca)
        if not aceitos or aceitos[0].conhecimento.get("addon_id") or self._outra_coisa(m["um"], aceitos[0].conhecimento):
            return None
        primeiro = aceitos[0].conhecimento
        outra = self._continuar_fato(m["dois"], primeiro)
        achados = [c for c in self._fatos_da_pergunta(outra) if c["id"] != primeiro["id"]] if outra else []
        if not achados:
            return None
        etapas.marcar("Conversa pessoal", {"duas coisas": [m["um"], outra]})
        dois = [primeiro, achados[0]]
        return "\n\n".join(c["conteudo"] for c in dois), "conhecimento", [self._fonte(c) for c in dois]
