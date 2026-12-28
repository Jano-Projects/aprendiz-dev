"""
Revisão de texto (addons de norma) e a Ponte Jano: entender e executar
pedidos nas ferramentas (Calculadora RTC, JasperLivre).

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import json
import re
from typing import Any
from aprendiz.capacidades import revisao
from aprendiz.capacidades.ponte import ErroPonte, Pedido as PedidoPonte
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.core.comum import Etapas, MSG_SEM_NORMA


class PonteMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ================================================================ REVISÃO
    def normas_disponiveis(self) -> list[dict[str, Any]]:
        """Normas dos addons ativos (para a interface e a configuração)."""
        return sorted((n.resumo() for n in self.revisor.normas().values()),
                      key=lambda n: n["nome"])

    def revisar_texto(self, texto: str, norma_id: str | None = None) -> dict[str, Any]:
        """Revisão pedida pela interface (tela Revisar texto)."""
        texto = (texto or "").strip()
        if not texto:
            raise ValueError("Escreva um texto para revisar.")
        norma, motivo = self.revisor.escolher(
            norma_id or None, texto=texto,
            padrao=self.configuracoes.valor("revisao.norma") or None)
        if not norma:
            raise ValueError("Nenhum addon de norma está ativo. Instale um dos addons de "
                             "português da loja oficial (Brasil, Portugal, Angola…).")
        resultado = self.revisor.revisar(texto, norma)
        resultado["motivo"] = motivo
        return resultado

    def _ponte(self, mensagem: str, contexto: dict[str, Any],
               etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Uma volta da Ponte Jano: reconhece o comando (ou a resposta a uma
        pergunta anterior da ponte), pergunta o que falta, pede confirmação
        quando a ação grava algo e, por fim, chama a ferramenta. Uma frase com
        dois ou três comandos ("adiciona o café e calcula a nota") executa um
        depois do outro (2.15).
        """
        ferramenta = contexto["ferramenta"]
        self.ponte.frases_do_dono = self._frases_da_ponte()
        lista = self.ponte.o_que_posso_pedir(mensagem, ferramenta)
        if lista:
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "situacao": "o que posso pedir"})
            return lista, "ferramenta", []
        anterior = (((contexto.get("resposta") or {}).get("meta") or {}).get("ponte") or {})
        frases = self._ponte_frases(mensagem, ferramenta, anterior, etapas)
        if frases:
            return frases, "ferramenta", []
        fila: list[PedidoPonte] = []
        pedido: PedidoPonte | str | None = None
        if (anterior.get("pendente") or {}).get("ferramenta") == ferramenta:
            pedido = self.ponte.continuar(PedidoPonte.de_dict(anterior["pendente"]), mensagem,
                                          bool(anterior.get("confirmar")), anterior.get("opcoes"))
            if pedido == "cancelado":
                etapas.marcar("Ponte", {"ferramenta": ferramenta, "cancelado": True})
                resto = len(anterior.get("fila") or [])
                return "Tudo bem, não fiz nada." + (
                    f" Também deixei de lado {'o outro pedido' if resto == 1 else f'os outros {resto} pedidos'} da frase."
                    if resto else ""), "ferramenta", []
            if pedido is not None:
                fila = [PedidoPonte.de_dict(d) for d in anterior.get("fila") or []]
        repeticao = False
        if pedido is None:
            # Vários comandos na frase vêm antes da frase inteira: lida inteira, "adiciona o café e
            # calcula a nota" viraria só "calcula a nota".
            varios = self.ponte.dividir(mensagem, ferramenta)
            inteira = self.ponte.interpretar(mensagem, ferramenta)
            # A divisão só vale se não deixar mais coisa faltando do que a frase lida inteira.
            if varios and (inteira is None or sum(len(p.falta) for p in varios) <= len(inteira.falta)):
                pedido, fila = varios[0], varios[1:]
            else:
                pedido = inteira
        if pedido is None and (anterior.get("ultimo") or {}).get("ferramenta") == ferramenta:
            # "de novo", "agora para 01/01/2028", "e com o chocolate?" (2.14)
            pedido = self.ponte.repetir(PedidoPonte.de_dict(anterior["ultimo"]), mensagem)
            repeticao = pedido is not None
        if pedido is None:
            return None

        textos: list[str] = []
        tipo = "ferramenta"
        sozinho = not fila
        while True:
            texto, tipo, situacao = self._executar_pedido(pedido, ferramenta, etapas, repeticao,
                                                          numero=len(textos) + 1 if (fila or textos) else 0)
            textos.append(texto)
            if situacao == "pendente":
                if fila:     # a pergunta (o que falta, confirmação, opções) segura o resto da frase
                    etapas.meta["ponte"]["fila"] = [p.como_dict() for p in fila]
                break
            if situacao == "falhou" and fila:
                nomes = ", ".join(f"**{self.ponte.titulo(ferramenta, p.acao)}**" for p in fila)
                textos.append(f"Como este passo não deu certo, não segui com: {nomes}.")
                break
            if not fila:
                # Pedido reconhecido logo depois de uma frase que o Aprendiz não entendeu: talvez fosse o
                # mesmo pedido, dito do jeito da pessoa. Oferece aprender (2.16).
                oferta = self._oferecer_frase(contexto, pedido, situacao, sozinho, repeticao)
                if oferta:
                    textos.append(oferta[0])
                    etapas.meta["ponte"]["aprender"] = oferta[1]
                break
            pedido, fila, repeticao = fila[0], fila[1:], False
        return "\n\n".join(textos), tipo, []

    # ------------------------------------------------------------ frases do dono (2.16)
    _ENSINAR_FRASE = re.compile(
        r"^\s*(?:quando|se)\s+eu\s+(?:disser|falar|pedir|escrever)\s+[\"“']?(?P<frase>.+?)[\"”']?\s*,\s*"
        r"(?:é|e|quer dizer|quero dizer|significa|faça|faca|faz|entenda)\s+[\"“']?(?P<comando>.+?)[\"”']?\s*[.!]?$",
        re.IGNORECASE)
    _ESQUECER_FRASE = re.compile(r"^\s*(?:esquece|esqueça|esqueca)\s+a\s+frase\s+[\"“']?(?P<frase>.+?)[\"”']?\s*[.!]?$",
                                 re.IGNORECASE)
    _ACEITAR = {"aprenda", "aprende", "sim aprenda", "sim aprende", "pode aprender", "sim pode aprender", "aprenda sim"}
    _LISTAR = {"quais frases voce aprendeu", "quais frases voce aprendeu aqui", "frases aprendidas",
               "que frases voce aprendeu", "o que voce aprendeu aqui"}

    def _frases_da_ponte(self) -> dict[str, dict[str, list[str]]]:
        try:
            dados = json.loads(self.banco.obter_meta("ponte.frases") or "{}")
        except ValueError:
            return {}
        return dados if isinstance(dados, dict) else {}

    def _guardar_frases_da_ponte(self, dados: dict[str, dict[str, list[str]]]) -> None:
        self.banco.definir_meta("ponte.frases", json.dumps(dados, ensure_ascii=False))

    def _aprender_frase(self, ferramenta: str, acao: str, frase: str) -> None:
        frase = frase.strip(" ?!.")
        dados = self._frases_da_ponte()
        # A frase passa a ser só desta ação (se antes era de outra, sai de lá).
        for lista in dados.get(ferramenta, {}).values():
            if frase in lista:
                lista.remove(frase)
        dados.setdefault(ferramenta, {}).setdefault(acao, []).append(frase)
        self._guardar_frases_da_ponte(dados)

    def _ponte_frases(self, mensagem: str, ferramenta: str, anterior: dict[str, Any],
                      etapas: Etapas) -> str | None:
        """Ensinar, aceitar, listar e esquecer frases do dono para os comandos da ferramenta."""
        chave = normalizar(mensagem).strip(" ?!.,")
        oferta = anterior.get("aprender") or {}
        if oferta.get("ferramenta") == ferramenta and chave in self._ACEITAR:
            self._aprender_frase(ferramenta, oferta["acao"], oferta["frase"])
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "aprendeu": oferta})
            return f"Combinado: daqui em diante, *{oferta['frase']}* é **{oferta['acao']}**."
        m = self._ENSINAR_FRASE.match(mensagem)
        if m:
            comando = self.ponte.interpretar(m["comando"], ferramenta)
            if comando is None:
                return (f"Não reconheci *{m['comando']}* como um comando desta ferramenta. Use uma das frases de "
                        "*o que posso pedir aqui?* depois da vírgula.")
            self._aprender_frase(ferramenta, comando.acao, m["frase"])
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "aprendeu": {"frase": m["frase"], "acao": comando.acao}})
            return (f"Combinado: quando você disser *{m['frase'].strip(' ?!.')}*, eu faço **{self.ponte.titulo(ferramenta, comando.acao)}**. "
                    "Para desfazer: *esquece a frase …*.")
        m = self._ESQUECER_FRASE.match(mensagem)
        if m:
            alvo = normalizar(m["frase"]).strip(" ?!.")
            dados = self._frases_da_ponte()
            for lista in dados.get(ferramenta, {}).values():
                for f in list(lista):
                    if normalizar(f) == alvo:
                        lista.remove(f)
                        self._guardar_frases_da_ponte(dados)
                        return f"Esqueci a frase *{f}*."
            return f"Não aprendi nenhuma frase *{m['frase']}* aqui."
        if chave in self._LISTAR:
            aprendidas = {a: l for a, l in self._frases_da_ponte().get(ferramenta, {}).items() if l}
            if not aprendidas:
                return ("Ainda não aprendi frases suas aqui. Ensine assim: *quando eu disser fecha a conta, é "
                        "calcula a nota*.")
            linhas = [f"- **{a}**: " + ", ".join(f"*{f}*" for f in l) for a, l in aprendidas.items()]
            return "Frases que aprendi com você nesta ferramenta:\n" + "\n".join(linhas)
        return None

    def _oferecer_frase(self, contexto: dict[str, Any], pedido: PedidoPonte, situacao: str,
                        sozinho: bool, repeticao: bool) -> tuple[str, dict[str, str]] | None:
        resposta = contexto.get("resposta") or {}
        frase = (contexto.get("pergunta") or "").strip()
        if (situacao != "feito" or not sozinho or repeticao or not frase
                or (resposta.get("meta") or {}).get("tipo") != "desconhecido"):
            return None
        chave = normalizar(frase)
        if "?" in frase or len(chave.split()) > 8 or re.match(
                r"(?:o que|como|por que|porque|qual|quais|quando|onde|quanto|quem)\b", chave):
            return None
        return (f"*Antes você escreveu “{frase}”. Se era este mesmo pedido, diga **aprenda** e da próxima vez "
                "eu entendo assim.*",
                {"ferramenta": pedido.ferramenta, "acao": pedido.acao, "frase": frase})

    def _executar_pedido(self, pedido: PedidoPonte, ferramenta: str, etapas: Etapas,
                         repeticao: bool, numero: int = 0) -> tuple[str, str, str]:
        """
        Um pedido da ponte: pergunta o que falta, pede confirmação ou chama a
        ferramenta. Devolve (texto, tipo, situação), com situação "feito",
        "pendente" (esperando a pessoa) ou "falhou". `numero` > 0 numera os
        passos de uma frase com vários comandos.
        """
        passo = f"**{numero}.** " if numero else ""
        info = {"ferramenta": ferramenta, **pedido.como_dict()}
        if pedido.falta:
            etapas.marcar("Ponte", {**info, "situacao": "falta informação"})
            etapas.meta["ponte"] = {"pendente": pedido.como_dict()}
            return passo + self.ponte.pergunta_falta(pedido), "ferramenta", "pendente"
        if self.ponte.precisa_confirmar(pedido) and not pedido.confirmado:
            etapas.marcar("Ponte", {**info, "situacao": "aguardando confirmação"})
            etapas.meta["ponte"] = {"pendente": pedido.como_dict(), "confirmar": True}
            acao = self.ponte.acao(ferramenta, pedido.acao) or {}
            texto = f"Vou fazer isto: **{self.ponte.titulo(ferramenta, pedido.acao)}**"
            valores = self.ponte.valores(pedido)
            if valores:
                texto += f"\n{valores}"
            if acao.get("descricao"):
                texto += f"\n{acao['descricao']}"
            return passo + texto + "\nConfirma? (sim/não)", "ferramenta", "pendente"
        # O pedido executado fica guardado para "de novo" e "agora para 2028" (2.14),
        # mesmo quando falha: "não, era 01/03/2027" corrige o que deu errado.
        ultimo = {**pedido.como_dict(), "confirmado": False, "falta": []}
        aviso = ""
        if repeticao:
            valores = self.ponte.valores(pedido)
            aviso = f"Refiz: **{self.ponte.titulo(ferramenta, pedido.acao)}**" + (f" ({valores})" if valores else "") + ".\n\n"
        try:
            retorno = self.ponte.chamar(pedido)
        except ErroPonte as erro:
            etapas.marcar("Ponte", {**info, "erro": erro.codigo})
            etapas.meta["ponte"] = {"ultimo": ultimo}
            return passo + erro.mensagem, "ferramenta", "falhou"

        etapas.marcar("Ponte", {**info, "ok": bool(retorno.get("ok")), "repeticao": repeticao})
        if retorno.get("ok"):
            etapas.meta["ponte"] = {"resultado": retorno.get("resultado"), "ultimo": ultimo}
            return passo + aviso + (retorno.get("mensagem") or "Feito."), "ferramenta", "feito"
        erro = retorno.get("erro") or {}
        # A ferramenta pede para escolher ("chocolate em barra ou bombom?").
        if erro.get("opcoes") and erro.get("campo"):
            pedido.parametros.pop(erro["campo"], None)
            pedido.falta = [erro["campo"]]
            etapas.meta["ponte"] = {"pendente": pedido.como_dict(), "opcoes": erro["opcoes"]}
            opcoes = "\n".join(f"- {o}" for o in erro["opcoes"])
            return passo + f"{erro.get('mensagem') or 'Qual delas?'}\n\n{opcoes}", "ferramenta", "pendente"
        etapas.meta["ponte"] = {"ultimo": ultimo}
        return passo + (erro.get("mensagem") or "A ferramenta não conseguiu executar."), "erro", "falhou"

    def _revisao(self, pedido, consulta, etapas: Etapas) -> tuple[str, str, list] | None:
        """Atende um pedido de revisão; None = deixa o pipeline seguir."""
        if not pedido.explicito and self._dono_ensinou_exatamente(consulta):
            return None
        texto_base = pedido.texto or " ".join(pedido.opcoes)
        norma, motivo = self.revisor.escolher(
            texto_norma=pedido.norma_texto, texto=texto_base,
            padrao=self.configuracoes.valor("revisao.norma") or None)
        if norma is None:
            if not pedido.explicito:
                return None
            etapas.marcar("Revisão", {**pedido.como_dict(), "norma": "nenhuma ativa"})
            return MSG_SEM_NORMA, "revisao", []
        aviso = ""
        if pedido.norma_texto and motivo != "pedida":
            aviso = f"*Não tenho a norma “{pedido.norma_texto}”; usei {norma.nome}.*\n\n"

        if pedido.acao == "grafar":
            return self._grafar(pedido, etapas)

        if pedido.acao == "comparar":
            opcoes = self.revisor.comparar(pedido.opcoes, norma)
            etapas.marcar("Revisão", {**pedido.como_dict(), "norma": norma.nome,
                                      "certas": [o["opcao"] for o in opcoes if o["certa"]]})
            return aviso + revisao.descrever_comparacao(opcoes, norma.resumo()), "revisao", []

        resultado = self.revisor.revisar(pedido.texto, norma)
        etapas.meta["revisao"] = {**resultado, "motivo": motivo}
        etapas.marcar("Revisão", {**pedido.como_dict(), "norma": norma.nome, "motivo": motivo,
                                  "apontamentos": len(resultado["apontamentos"])})
        return aviso + revisao.descrever(resultado, motivo), "revisao", []

    def _grafar(self, pedido, etapas: Etapas) -> tuple[str, str, list] | None:
        """'como se escreve económico?' → a grafia em cada norma ativa."""
        grafias = self.revisor.grafar(pedido.texto)
        ativas = self.revisor.normas()
        pedida = self.revisor.resolver_norma(pedido.norma_texto) if pedido.norma_texto else None
        etapas.marcar("Revisão", {**pedido.como_dict(), "normas": len(grafias)})
        if not any(grafias.values()):
            return None                       # deixa a busca tentar (talvez o dono ensinou)
        if pedida and grafias.get(pedida.id):
            formas = " ou ".join(f"**{f}**" for f in grafias[pedida.id])
            texto = f"Na norma **{pedida.nome}**, escreve-se {formas}."
            outras = {i: f for i, f in grafias.items() if i != pedida.id and f}
            if outras:
                texto += "\n\nNas outras normas instaladas:\n\n" + "\n".join(
                    f"- **{ativas[i].nome}:** {' ou '.join(f)}"
                    for i, f in sorted(outras.items(), key=lambda par: ativas[par[0]].nome))
            return texto, "revisao", []
        linhas = [f"- **{ativas[i].nome}:** " + (" ou ".join(f"**{x}**" for x in f)
                                                 if f else "não encontrei")
                  for i, f in sorted(grafias.items(), key=lambda par: ativas[par[0]].nome)]
        return f"Como se escreve *{pedido.texto}*:\n\n" + "\n".join(linhas), "revisao", []
