"""
Juntar respostas (panorama e perguntas compostas, 1.0) e o diálogo: "não
entendi", "não era isso", "e em...?", opiniões.

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import re
from typing import Any
from aprendiz.capacidades.dialogo import SO_SEM_ASSUNTO
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.cofre import protegido
from aprendiz.core.comum import (
    Etapas, MAX_ITENS_PANORAMA, MAX_PARTES_COMPOSTO, MAX_PROFUNDIDADE, PALAVRAS_COMUNS_ASSUNTO,
    _DIVISOR_COMPOSTO, _PARTE_PERGUNTA, _capitalizar,
)


class DialogoMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ================================================================ JUNTAR (1.0)
    def _so_o_assunto(self, assunto: str, enxugar: bool = False):
        """
        O assunto processado. Com enxugar=True (e o addon de vetores), sem as
        palavras mais comuns da língua: "fazer um bolo" → "bolo".
        """
        proc = self.linguagem.processar(assunto)
        lexico = self.linguagem.lexico
        if enxugar and lexico.tem_vetores:
            fortes = [p for p in proc.conteudo if not lexico.frequente(p, PALAVRAS_COMUNS_ASSUNTO)]
            if fortes and len(fortes) < len(proc.conteudo):
                proc = self.linguagem.processar(" ".join(fortes))
        return proc if proc.radicais else None

    def _panorama(self, assunto: str, etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Tudo o que a base sabe sobre um assunto, numa lista: os conhecimentos
        que têm TODAS as palavras do assunto. O que o dono ensinou vem primeiro.
        """
        # 1º o assunto inteiro ("acordo ortográfico"); se nada tiver TODAS as
        # palavras, o assunto enxuto ("o que tenho que fazer com o carro" → "carro").
        docs, proc = [], None
        for enxugar in (False, True):
            proc = self._so_o_assunto(assunto, enxugar)
            if proc is None:
                return None
            alvo = set(proc.radicais)
            for linha in self.banco.buscar_fts(" OR ".join(f'"{r}"' for r in alvo), 40):
                doc = self.banco.obter_conhecimento(linha["id"])
                if doc and doc.get("tipo") != "verbete" and alvo <= set(doc["texto_busca"].split()):
                    docs.append(doc)
            if docs:
                break
        docs = [{**d, "conteudo": self._visivel(d)} if protegido(d["conteudo"]) else d for d in docs]
        docs.sort(key=lambda d: bool(d.get("addon_id")))  # do dono primeiro (sort estável)
        etapas.marcar("Panorama", {"assunto": " ".join(proc.conteudo), "encontrou": len(docs)})
        if not docs:
            return None
        mostrados = docs[:MAX_ITENS_PANORAMA]
        # Como a pessoa escreveu (com acentos), sem o artigo do começo.
        nome = re.sub(r"^(?:o|a|os|as|um|uma|uns|umas)\s+", "", assunto.strip(" ?!.,"), flags=re.I)
        cabeca = (f"Sobre **{nome}**, encontrei isto:" if len(mostrados) > 1
                  else f"Sobre **{nome}**, encontrei uma coisa:")
        itens = [f"- **{_capitalizar(d['pergunta'])}:** {d['conteudo']}" if d.get("pergunta")
                 else f"- {d['conteudo']}" for d in mostrados]
        resto = len(docs) - len(mostrados)
        rodape = f"\n\n*E mais {resto}. Pergunte algo mais específico para ver.*" if resto else ""
        return cabeca + "\n\n" + "\n".join(itens) + rodape, "conhecimento", [self._fonte(d) for d in mostrados]

    def _composto(self, mensagem: str, busca: str, etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Várias perguntas numa mensagem só. Cada parte é buscada sozinha; se
        pelo menos duas acham respostas DIFERENTES, a resposta junta todas.
        Se só uma acha, mas outra parte é claramente uma PERGUNTA ("qual…",
        "quando…"), entrega o que existe e diz o que faltou.
        """
        partes = [p.strip(" ?!.,") for p in _DIVISOR_COMPOSTO.split(mensagem)]
        partes = [p for p in partes if p][:MAX_PARTES_COMPOSTO]
        if len(partes) < 2:
            return None
        achados, faltaram, vistos = [], [], set()
        for parte in partes:
            proc = self.linguagem.processar(parte)
            if not proc.conteudo:
                continue
            _, aceitos, _ = self.buscar(proc, busca)
            if aceitos and aceitos[0].id not in vistos:
                vistos.add(aceitos[0].id)
                achados.append((parte, aceitos[0].conhecimento))
            elif not aceitos and _PARTE_PERGUNTA.match(normalizar(parte)):
                faltaram.append(parte)
        if len(achados) < (1 if faltaram else 2):
            return None
        etapas.marcar("Pedido composto", {"partes": [p for p, _ in achados], "faltaram": faltaram})
        texto = "\n\n".join(f"**{_capitalizar(p)}?**\n{d['conteudo']}" for p, d in achados)
        if faltaram:
            texto += "\n\n*Ainda não fui ensinado sobre: " + "; ".join(faltaram) + ".*"
        return texto, "conhecimento", [self._fonte(d) for _, d in achados]

    # ================================================================ DIÁLOGO
    def _dialogo(self, mensagem: str, consulta, busca: str, resposta: str, etapas: Etapas,
                 contexto: dict[str, Any], profundidade: int):
        """
        Etapa de diálogo. Devolve ((texto, tipo, fontes) ou None, leitura).
        Quando a mensagem tem um cumprimento na frente ou é a continuação da
        pergunta anterior, o pipeline roda de novo com a mensagem tratada, e
        a resposta ganha o cumprimento na frente.
        """
        if self._dono_ensinou_exatamente(consulta):
            return None, None  # o que o dono ensinou vale mais
        leitura = self.dialogo.ler(mensagem, consulta.tokens)
        anterior = contexto.get("pergunta")
        tokens_resto = self.linguagem.processar(leitura.resto).tokens if leitura.abertura else consulta.tokens
        leitura.continuacao = self.dialogo.continuar(tokens_resto, leitura.resto, anterior,
                                                     self.compreensao)
        etapas.marcar("Diálogo", leitura.como_dict())

        def com_abertura(resultado):
            texto, tipo, fontes = resultado
            return (f"{leitura.abertura} {texto}" if leitura.abertura else texto), tipo, fontes

        # Continuação: "e em Portugal?" → a pergunta anterior reescrita.
        if leitura.continuacao:
            etapas.meta["entendida"] = leitura.continuacao
            texto, tipo, fontes = self._pipeline(leitura.continuacao, busca, resposta, etapas,
                                                 contexto, profundidade + 1)
            return com_abertura((f"*Entendi: “{leitura.continuacao}”.*\n\n{texto}", tipo, fontes)), leitura

        ato = leitura.ato
        acao = ato["acao"] if ato else None
        tem_assunto = bool(leitura.assunto_real)
        if acao in ("crise", "acolher"):
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao})
            return (self.dialogo.texto(ato, mensagem, leitura.assunto), "dialogo", []), leitura
        if acao == "convidar" and not tem_assunto:
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao})
            return com_abertura((self.dialogo.texto(ato, mensagem), "dialogo", [])), leitura
        if acao in SO_SEM_ASSUNTO and not tem_assunto:
            return com_abertura(self._ato_de_contexto(ato, mensagem, busca, resposta, etapas,
                                                      contexto, profundidade)), leitura
        if acao == "opinar":
            return com_abertura(self._opinar(ato, mensagem, leitura, busca, resposta, etapas,
                                             contexto, profundidade)), leitura

        # Pedido COM assunto ("consegue me ajudar com a senha do wifi?") ou
        # cumprimento + pergunta: segue com o que interessa.
        if acao == "convidar" and leitura.assunto and leitura.vago and ato.get("assunto_vago"):
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao, "assunto vago": leitura.assunto})
            return com_abertura((self.dialogo.texto(ato, mensagem, leitura.assunto, vago=True),
                                 "dialogo", [])), leitura
        if acao == "convidar" and leitura.assunto:
            return com_abertura(self._pipeline(leitura.pergunta or leitura.assunto, busca,
                                               resposta, etapas, contexto, profundidade + 1)), leitura
        if leitura.abertura and leitura.resto:
            etapas.meta.setdefault("entendida", leitura.resto)
            return com_abertura(self._pipeline(leitura.resto, busca, resposta, etapas,
                                               contexto, profundidade + 1)), leitura
        return None, leitura

    def _ato_de_contexto(self, ato: dict, mensagem: str, busca: str, resposta: str,
                         etapas: Etapas, contexto: dict[str, Any], profundidade: int):
        """Atos que reagem à resposta anterior: não entendi, não era isso, sim, não."""
        acao = ato["acao"]
        anterior = contexto.get("resposta") or {}
        meta = anterior.get("meta") or {}
        etapas.marcar(f"Diálogo · {ato['id']}", {
            "ação": acao, "resposta anterior": meta.get("tipo") or "nenhuma"})
        padrao = (self.dialogo.texto(ato, mensagem), "dialogo", [])

        # 2.0: com teia, "não entendi" vai mais FUNDO em vez de repetir o texto.
        # Se a resposta anterior não explicou os porquês, explica; se já
        # explicou, desce até a BASE: o que é cada conceito em que ela se apoiou.
        if acao == "reformular" and meta.get("tipo") == "conhecimento" and meta.get("fontes"):
            fundo = self._explicar_mais_fundo(meta, mensagem, etapas)
            if fundo:
                return fundo
        if acao == "reformular" and meta.get("tipo") == "conhecimento" and meta.get("fontes"):
            # A resposta anterior pode ter sido um resumo (Direta/Extrativa):
            # mostra o texto inteiro de onde ela saiu, se ele trouxer algo a mais.
            ja_dito = anterior.get("texto") or ""
            partes, fontes, origem = [], [], []
            for f in meta["fontes"][:2]:
                c = self.banco.obter_conhecimento(f["id"])
                if not c:
                    continue
                fontes.append(self._fonte(c))
                origem.append(f"**{f['titulo']}**" + (f" (addon {f['addon']})" if f.get("addon") else ""))
                visivel = self._visivel(c)
                if visivel.strip() not in ja_dito:
                    partes.append(visivel)
            if partes:
                texto = ("Vou mostrar de outro jeito: este é o texto completo de onde tirei a "
                         "resposta.\n\n" + "\n\n".join(partes)
                         + "\n\nSe ainda não ficou claro, me diga qual parte e eu procuro de novo.")
                return texto, "conhecimento", fontes
            if origem:
                return (self.dialogo.texto(ato, mensagem) + "\n\nA resposta anterior já era o "
                        "texto inteiro que eu tenho, e veio de " + ", ".join(origem) + "."), \
                    "dialogo", fontes
        if acao == "reformular" and meta.get("tipo") == "desconhecido":
            return ("Eu quis dizer que ainda não aprendi nada sobre isso: não está no que você "
                    "me ensinou nem nos addons ativos. Se você souber a resposta, clique em "
                    "**Ensinar isso** e eu passo a saber."), "dialogo", []

        if acao == "outras_opcoes" and anterior:
            # 2.6: "não era isso" também é uma avaliação (👎) da resposta anterior.
            if meta.get("tipo") in ("conhecimento", "incerto") and meta.get("fontes") \
                    and contexto.get("pergunta") and not meta.get("opcoes"):
                self._avaliar_fonte(contexto["pergunta"], meta["fontes"][0]["id"], False,
                                    "nao_era_isso")
            usados = {f["id"] for f in meta.get("fontes") or []}
            busca_anterior = next((e for e in (meta.get("explicacao") or {}).get("etapas", [])
                                   if e["nome"].startswith("Busca")), None)
            outros = [c["titulo"] for c in (busca_anterior or {}).get("dados", {}).get("candidatos", [])
                      if c["id"] not in usados][:4]
            texto = ("Desculpe, então não acertei. Se você souber a resposta certa, clique em "
                     "**Corrigir** embaixo da minha resposta: a correção vira um ensinamento.")
            if outros:
                texto = ("Desculpe! Talvez você estivesse procurando um destes:\n\n"
                         + "\n".join(f"- {t}" for t in outros) + "\n\n" + texto.split(". ", 1)[1])
            return texto, "dialogo", []

        rec = meta.get("recomendacao")
        if acao == "confirmar" and rec and rec.get("acao") == "ativar" and contexto.get("pergunta"):
            self.definir_addon_ativo(rec["id"], True)
            pergunta = contexto["pergunta"]
            etapas.marcar("Diálogo · ativar addon", {"addon": rec["nome"]})
            texto, tipo, fontes = self._pipeline(pergunta, busca, resposta, etapas,
                                                 {"pergunta": None, "resposta": None},
                                                 profundidade + 1)
            return (f"Ativei o addon **{rec['nome']}**. Sobre “{pergunta}”:\n\n{texto}",
                    tipo, fontes)
        if acao == "negar" and rec:
            return "Tudo bem, deixei como está. Se precisar, é só perguntar.", "dialogo", []
        return padrao

    def _opinar(self, ato: dict, mensagem: str, leitura, busca: str, resposta: str,
                etapas: Etapas, contexto: dict[str, Any], profundidade: int):
        """
        "O que você acha de X?": o Aprendiz não tem opinião própria e diz isso
        com franqueza; em seguida mostra o que SABE sobre X (se souber).
        Sem assunto ("o que você acha?"), o assunto é a pergunta anterior.
        """
        assunto = leitura.assunto if leitura.assunto_real else None
        if not assunto and contexto.get("pergunta"):
            assunto = contexto["pergunta"]
        etapas.marcar(f"Diálogo · {ato['id']}", {"ação": "opinar", "assunto": assunto or "—"})
        texto = self.dialogo.texto(ato, mensagem, assunto)
        if not assunto:
            return texto, "dialogo", []
        # Opinião sobre um tema aberto ("o que você acha da vida?"): é uma pergunta
        # reflexiva, e não uma busca pela palavra "vida" na base.
        for forma in (assunto, f"o que é a {assunto}", f"o que é o {assunto}"):
            tema = self.dialogo.ler(forma, self.linguagem.processar(forma).tokens)
            if tema.ato and tema.ato["acao"] == "refletir":
                etapas.marcar("Diálogo · reflexão", {"ato": tema.ato["id"], "tema": assunto})
                return self.dialogo.texto(tema.ato, mensagem, assunto), "dialogo", []
        sub = Etapas()
        achado, tipo, fontes = self._pipeline(assunto, busca, resposta, sub,
                                              {"pergunta": None, "resposta": None},
                                              MAX_PROFUNDIDADE)  # sem diálogo de novo
        etapas.lista.extend(sub.lista)
        if tipo == "conhecimento":
            return f"{texto}\n\nO que eu sei sobre **{assunto}**:\n\n{achado}", tipo, fontes
        return (f"{texto}\n\nE sobre **{assunto}** ainda não aprendi nada. Se quiser, me conte "
                "o que você pensa: escreva `anote: ...` e eu guardo."), "dialogo", []
