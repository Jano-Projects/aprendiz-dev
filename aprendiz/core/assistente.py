"""
O pipeline: a classe que junta linguagem, memória e algoritmos.

Fluxo de uma mensagem (método `responder`):

    mensagem
       │
       ├─ 1. Normalização ........ linguagem.processar()
       ├─ 2. Ensino explícito? ... "aprenda que X é Y" / "pergunta: ... resposta: ..."
       ├─ 2a. Revisão de texto ... "revise: ..." / "o certo é X ou Y?" (addon de norma)
       ├─ 3. Interpretação ....... intenção (Naive Bayes) + entidades (regex)
       ├─ 4. Intenção social? .... "oi", "obrigado", "ajuda" → resposta pronta
       ├─ 4b. Compreensão ........ tipo da pergunta; perguntas sobre o Aprendiz
       ├─ 5. Busca ............... algoritmo escolhido no seletor
       ├─ 6. Modo estrito ........ nada acima do limiar → antes de desistir:
       │                           fora de alcance? busca por sentido (vetores)?
       │                           algum addon da loja trata disso?
       └─ 7. Resposta ............ algoritmo de resposta escolhido no seletor

As etapas 4b e 6 só fazem algo com um addon de compreensão ativo (0.7+);
veja capacidades/compreensao.py.

Cada etapa registra o que fez e quanto tempo levou. Esse registro vira a
"explicação" exibida no Monitor da interface.

Desde a 2.22 a classe está dividida em partes (mixins), uma por assunto,
nos arquivos core/assistente_*.py; as constantes ficam em core/comum.py.
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable
from aprendiz.algoritmos import BUSCAS, RESPOSTAS, ContextoBusca
from aprendiz.algoritmos.base import Candidato
from aprendiz.aplicativo.configuracoes import Configuracoes
from aprendiz.capacidades.compreensao import Compreensao, FRASE_TIPO, resposta_dinamica
from aprendiz.capacidades.dialogo import Dialogo
from aprendiz.capacidades.dicionario import Dicionario
from aprendiz.core import monitor
from aprendiz.capacidades import revisao
from aprendiz.capacidades.ponte import Ponte
from aprendiz.core.expressao import Expressao
from aprendiz.core.padroes import Padroes
from aprendiz.core.teia import Teia
from aprendiz.core import pendencias

MAX_COMANDOS = 2          # pedidos prontos para a ferramenta abaixo de uma resposta (2.25)
from aprendiz import __version__
from aprendiz.memoria.banco import lista_json, teia_de
from aprendiz.capacidades import raciocinio
from aprendiz.linguagem import ClassificadorIntencoes, Linguagem, extrair_entidades
from aprendiz.capacidades import memoria_chat
from aprendiz.linguagem.intencoes import corrigir_para_exemplos
from aprendiz.linguagem.normalizador import VERSAO_NORMALIZACAO, normalizar, remover_acentos
from aprendiz.memoria import Banco
from aprendiz.memoria.cofre import Cofre, protegido
from aprendiz.core.comum import (  # noqa: F401 (alguns são reexportados)
    Etapas, INTENCOES_SOCIAIS, MARGEM_MINIMA_SOCIAL, MAX_ELOS_VERBETE, MAX_PROFUNDIDADE,
    MAX_TOKENS_SOCIAL, MSG_FORMATO_ENSINO, MSG_NAO_SEI, PADRAO_QUERO_ENSINAR, PADRAO_QUERO_FAZER,
    PROBABILIDADE_MINIMA_SOCIAL, _parecida,
    _pedido_atualizacao, sem_cortesia, texto_indexado,
)
from aprendiz.core.assistente_ensino import EnsinoMixin
from aprendiz.core.assistente_pessoal import PessoalMixin
from aprendiz.core.assistente_relato import RelatoMixin
from aprendiz.core.assistente_addons import AddonsMixin
from aprendiz.core.assistente_cofre import CofreMixin
from aprendiz.core.assistente_busca import BuscaMixin
from aprendiz.core.assistente_dialogo import DialogoMixin
from aprendiz.core.assistente_ponte import PonteMixin
from aprendiz.core.assistente_raciocinio import RaciocinioMixin
from aprendiz.core.assistente_agenda import AgendaMixin
from aprendiz.core.assistente_ajuste import AjusteMixin
from aprendiz.core.assistente_escolha import EscolhaMixin


class Assistente(EnsinoMixin, AddonsMixin, CofreMixin, BuscaMixin, DialogoMixin, RaciocinioMixin,
                 PonteMixin, AjusteMixin, EscolhaMixin, RelatoMixin, PessoalMixin, AgendaMixin):
    """
    O Assistente. Este arquivo tem a criação, o responder() e o pipeline; o resto
    está em partes, uma por assunto:

    - EnsinoMixin (core/assistente_ensino.py): Ensinar: gravar conhecimento, importar texto, reindexar e o ensino pelo chat
    - AddonsMixin (core/assistente_addons.py): Addons: inspecionar, instalar, agrupar, ativar e remover pacotes e addons
    - CofreMixin (core/assistente_cofre.py): Cofre (2.20) e esquecer pelo chat (2.20): itens sensíveis cifrados e o
    - BuscaMixin (core/assistente_busca.py): A etapa de busca do pipeline e as regras em volta dela: assunto declarado
    - DialogoMixin (core/assistente_dialogo.py): Juntar respostas (panorama e perguntas compostas, 1.0) e o diálogo: "não
    - RaciocinioMixin (core/assistente_raciocinio.py): Perguntas complexas (2.24): ler o caso, buscar cada parte e montar
    - PonteMixin (core/assistente_ponte.py): Revisão de texto (addons de norma) e a Ponte Jano: entender e executar
    - AjusteMixin (core/assistente_ajuste.py): Corrigir uma resposta e o ajuste pessoal da busca Calibrada (2.6)
    - EscolhaMixin (core/assistente_escolha.py): "Você quis dizer…?": as opções na dúvida e a escolha lembrada (2.29)
    - RelatoMixin (core/assistente_relato.py): a pessoa conta algo dela e o Aprendiz oferece para guardar (2.30)
    - PessoalMixin (core/assistente_pessoal.py): conversa sobre o que ela ensinou (2.31)
    - AgendaMixin (core/assistente_agenda.py): as datas do que ela ensinou (2.31)
    """

    def __init__(self, banco: Banco) -> None:
        self.banco = banco
        self.linguagem = Linguagem(banco)
        self.contexto = ContextoBusca(banco=banco, linguagem=self.linguagem)
        self.teia = Teia(banco, self.linguagem)
        self.padroes = Padroes(banco)
        self._assunto_definicao: set[str] = set()
        self.atualizador = None   # aprendiz.aplicativo.atualizacao.Atualizador (os testes trocam a rede)
        self._addon_prioritario: str | None = None   # addon da ferramenta aberta (modo ferramenta)
        self._assunto_anterior: dict[str, Any] | None = None  # 2.22: de que tratou a resposta anterior
        self._mensagem_atual: str | None = None  # 2.23: o que a pessoa escreveu (sem reescritas)
        self._raras: dict[str, float] = {}
        self._raras_versao = -1
        self._df, self._df_total, self._df_versao = {}, 0, -1   # palavras do assunto de um "o que é X?"
        self.contexto.expressao = Expressao(banco)
        self.contexto.sinais_assunto = self._sinais_assunto
        self._carregar_ajuste()
        self.configuracoes = Configuracoes(banco)
        self.dicionario = Dicionario(banco, self.linguagem)
        self.compreensao = Compreensao(banco, self.linguagem)
        self.dialogo = Dialogo(banco, self.linguagem)
        self.revisor = revisao.Revisor(banco, self.linguagem.lexico)
        self.ponte = Ponte()   # ferramentas do Projeto Jano (docs/referencia/ponte.md)
        self.cofre = Cofre(banco)   # itens sensíveis cifrados (2.20, memoria/cofre.py)
        self._segredos: set[str] = set()        # textos a mascarar no que fica gravado (por resposta)
        self._precisa_cofre: str | None = None  # "criar"/"abrir": a resposta pede o cofre
        self._ensino_sensivel = False
        self.classificador = ClassificadorIntencoes()
        self._versao_classificador = -1
        self._frases_exatas: dict[str, str] = {}  # frase normalizada → intenção

        # Se as regras de normalização mudaram desde a última vez que este
        # banco foi aberto (atualização do app), refaz os textos de busca.
        self._garantir_indice()

    def recarregar(self) -> None:
        """
        Refaz todas as partes a partir do banco, como ao abrir o app. Usado
        depois de restaurar uma cópia completa (2.21), que troca o banco inteiro
        por baixo: caches, ajuste pessoal, addons de compreensão e o cofre
        (que volta fechado) precisam ser relidos.
        """
        atualizador = self.atualizador
        self.__init__(self.banco)   # type: ignore[misc]
        self.atualizador = atualizador

    def _assinatura_indice(self) -> str:
        """
        O que define como os textos de busca foram calculados: as regras de
        normalização e os addons de compreensão ativos (lemas e expressões
        mudam os radicais). Se a assinatura muda, a base é reindexada.
        """
        recursos = sorted(f"{a['id']}@{a['versao']}" for a in self.banco.listar_addons()
                          if a["ativo"] and a["total_recursos"])
        return "|".join([str(VERSAO_NORMALIZACAO), *recursos])

    def _garantir_indice(self, forcar: bool = False) -> None:
        self._gerar_perguntas_do_que_ja_sabe()
        if forcar or self.banco.obter_meta("assinatura_indice") != self._assinatura_indice():
            self.reindexar()


    # ================================================================ INTENÇÕES
    def _treinar_classificador(self) -> None:
        """(Re)treina o Naive Bayes quando o banco de linguagem muda."""
        if self._versao_classificador == self.banco.versao_linguagem:
            return
        exemplos = []
        self._frases_exatas = {}
        self._vocabulario_intencoes: dict[str, str] = {}   # palavra → radical (2.6)
        for e in self.banco.exemplos_intencoes(incluir_addons=True):
            processado = self.linguagem.processar(e["frase"], corrigir=False)
            exemplos.append((e["intencao"], processado.radicais_todos))
            if len(processado.tokens) == len(processado.radicais_todos):
                self._vocabulario_intencoes.update(zip(processado.tokens,
                                                       processado.radicais_todos))
            self._frases_exatas[" ".join(processado.tokens)] = e["intencao"]
        self.classificador.treinar(exemplos)
        self._versao_classificador = self.banco.versao_linguagem

    # ================================================================ CONVERSA
    def responder(self, mensagem: str, conversa_id: str | None = None,
                  busca: str | None = None, resposta: str | None = None,
                  ouvinte: Callable[[dict[str, Any]], None] | None = None,
                  ferramenta: str | None = None,
                  escolha: dict[str, str] | None = None) -> dict[str, Any]:
        """
        `escolha`: {"mensagem_id", "conhecimento_id"} quando a pessoa clicou numa das
        opções de "Você quis dizer…?" (2.29); `mensagem` é o título da opção.
        `ferramenta`: id da ferramenta de onde a conversa foi aberta (modo
        ferramenta). Só nesse modo o Aprendiz executa ações da Ponte Jano.
        """
        mensagem = mensagem.strip()
        if not mensagem:
            raise ValueError("Mensagem vazia.")
        # Sem escolha explícita, valem os algoritmos padrão das Configurações.
        busca = busca or self.configuracoes.valor("busca.padrao")
        resposta = resposta or self.configuracoes.valor("resposta.padrao")
        if busca not in BUSCAS:
            raise ValueError(f"Algoritmo de busca desconhecido: {busca}")
        if resposta not in RESPOSTAS:
            raise ValueError(f"Algoritmo de resposta desconhecido: {resposta}")

        # Conversa: cria uma nova se não vier id (ou se o id não existir).
        if not conversa_id or not self.banco.obter_conversa(conversa_id):
            titulo = mensagem[:48] + ("…" if len(mensagem) > 48 else "")
            conversa_id = self.banco.criar_conversa(titulo)["id"]
        contexto = self._contexto(conversa_id)
        if ferramenta:
            contexto["ferramenta"] = ferramenta
        # No modo ferramenta, as respostas do addon da ferramenta passam à frente
        # das de outros addons (ver buscar()); fora dele, ninguém tem prioridade.
        self._addon_prioritario = self.ponte.addon_da_ferramenta(ferramenta)
        self._assunto_anterior = self._assunto_da_conversa(contexto)
        self._mensagem_atual = mensagem   # 2.23: o assunto exato compara com as palavras da pessoa
        msg_usuario = self.banco.adicionar_mensagem(conversa_id, "usuario", mensagem)

        etapas = Etapas(ouvinte)
        self._segredos, self._precisa_cofre = set(), None
        try:
            texto_resposta, tipo, fontes = (
                self._escolha_pelo_botao(escolha, resposta, etapas) if escolha
                else self._pipeline(mensagem, busca, resposta, etapas, contexto))
        finally:
            self._assunto_anterior = None   # buscar() fora de uma conversa não herda nada
            self._mensagem_atual = None
        dica = self._dica_do_addon(ferramenta, tipo)
        if dica:
            texto_resposta += "\n\n" + dica

        meta = {
            "tipo": tipo,
            "pergunta": mensagem,
            "fontes": fontes,
            **etapas.meta,
            "explicacao": {
                "etapas": etapas.lista,
                "algoritmo_busca": busca,
                "algoritmo_resposta": resposta,
                "total_ms": etapas.total_ms,
                # 2.4: memória do processo ao terminar (Monitor → Desempenho).
                "memoria_mb": monitor.memoria_mb(),
            },
        }
        if self._precisa_cofre:
            # A interface mostra o botão do cofre e, depois de aberto, repete a mensagem.
            meta["cofre"] = {"acao": self._precisa_cofre,
                             "repetir": (memoria_chat.pedido_cofre(mensagem) or ("",))[0] != "abrir"}
        if self._segredos:
            # Cofre (2.20): o que fica GRAVADO (histórico, meta do Monitor, título da
            # conversa) leva o segredo mascarado; só a resposta ao vivo o mostra.
            meta = json.loads(self._mascarar(json.dumps(meta, ensure_ascii=False)))
            mascarada = self._mascarar(mensagem)
            if mascarada != mensagem:
                self.banco.atualizar_texto_mensagem(msg_usuario["id"], mascarada)
                msg_usuario = {**msg_usuario, "texto": mascarada}
                conversa = self.banco.obter_conversa(conversa_id) or {}
                if self._mascarar(conversa.get("titulo") or "") != conversa.get("titulo"):
                    self.banco.renomear_conversa(conversa_id, self._mascarar(conversa["titulo"]))
        if ferramenta:
            meta["ferramenta"] = ferramenta
            comandos = self._comandos_sugeridos(mensagem, contexto, tipo, fontes, ferramenta)
            if comandos:
                meta["comandos"] = comandos
            if self._anotar_pendencias(meta, ferramenta, pendencias.motivos_da_resposta(meta)):
                meta["pendencia"] = True
        msg_assistente = self.banco.adicionar_mensagem(conversa_id, "assistente",
                                                       self._mascarar(texto_resposta), meta)
        if self._segredos:
            msg_assistente = {**msg_assistente, "texto": texto_resposta}   # ao vivo, sem máscara
        return {
            "conversa_id": conversa_id,
            "mensagem_usuario": msg_usuario,
            "mensagem": msg_assistente,
        }

    # ------------------------------------------------------------------ perguntas sem resposta (2.25)
    @property
    def anotar_pendencias(self) -> bool:
        return self.banco.obter_meta(pendencias.CHAVE_DESLIGADO) != "1"

    def _anotar_pendencias(self, meta: dict[str, Any], ferramenta: str,
                           motivos: list[tuple[str, str, str]]) -> bool:
        """Guarda o que ficou sem resposta no modo ferramenta (veja core/pendencias.py). True se anotou."""
        if not motivos or not self.anotar_pendencias:
            return False
        addon_id = self.ponte.addon_da_ferramenta(ferramenta) or ""
        addon = self.banco.obter_addon(addon_id) if addon_id else None
        for motivo, texto, detalhe in motivos:
            texto = pendencias.limpar(self._mascarar(texto))
            if not texto:
                continue
            self.banco.registrar_pendencia(pendencias.chave(texto, ferramenta), {
                "ferramenta": ferramenta, "addon": addon_id if addon else "",
                "versao_addon": (addon or {}).get("versao") or "", "motivo": motivo, "texto": texto,
                "detalhe": pendencias.limpar(self._mascarar(detalhe)) if detalhe and detalhe != texto else "",
                "versao_app": __version__}, pendencias.MAX_PENDENCIAS)
        return True

    def _comandos_sugeridos(self, mensagem: str, contexto: dict[str, Any], tipo: str, fontes: list,
                            ferramenta: str) -> list[str]:
        """
        Pedidos prontos para a ferramenta (linhas C: do addon), preenchidos com o caso da pessoa: viram
        botões abaixo da resposta. Um clique pede o cálculo; a tela só muda se a pessoa quiser (2.25).
        """
        if tipo not in ("conhecimento", "incerto") or not fontes or not self.ponte.manifesto(ferramenta):
            return []
        leitura, dados = self._ler_caso(mensagem, contexto)
        valores = raciocinio.valores_do_caso(mensagem, dados, leitura.ditos)
        comandos: list[str] = []
        for fonte in fontes:
            doc = self.banco.obter_conhecimento(fonte["id"]) or {}
            modelo = (teia_de(doc) or {}).get("comando")
            texto = modelo and raciocinio.preencher_comando(modelo, valores)
            if texto and texto not in comandos and self.ponte.interpretar(texto, ferramenta):
                comandos.append(texto)
        return comandos[:MAX_COMANDOS]

    def ligar_pendencias(self, ligado: bool) -> None:
        if ligado:
            self.banco.remover_meta(pendencias.CHAVE_DESLIGADO)
        else:
            self.banco.definir_meta(pendencias.CHAVE_DESLIGADO, "1")

    def addon_da_ferramenta(self, ferramenta: str | None) -> dict[str, Any] | None:
        """O addon recomendado pela ferramenta e se ele está instalado e ativo (para a tela do modo ferramenta)."""
        addon_id = self.ponte.addon_da_ferramenta(ferramenta)
        if not addon_id:
            return None
        instalado = self.banco.obter_addon(addon_id)
        return {"id": addon_id, "instalado": bool(instalado),
                "ativo": bool(instalado and instalado.get("ativo")),
                "nome": (instalado or {}).get("nome") or addon_id}

    def _dica_do_addon(self, ferramenta: str | None, tipo: str) -> str | None:
        """
        Sem resposta no modo ferramenta e sem o addon da ferramenta: diz qual
        addon tira esse tipo de dúvida, em vez de deixar só o "não sei".
        """
        if not ferramenta or tipo != "desconhecido":
            return None
        addon = self.addon_da_ferramenta(ferramenta)
        if not addon or addon["ativo"]:
            return None
        nome = (self.ponte.manifesto(ferramenta) or {}).get("nome", ferramenta)
        if addon["instalado"]:
            return f"O addon **{addon['nome']}**, que tira dúvidas sobre {nome}, está desativado: ative-o em *Addons*."
        return (f"Dúvidas sobre {nome} ficam no addon **{addon['id']}** da loja oficial. Use o botão "
                "**Instalar o addon** acima da caixa de mensagem (precisa de internet só para baixar).")

    def _contexto(self, conversa_id: str) -> dict[str, Any]:
        """
        A última troca da conversa: a pergunta da pessoa e a resposta (com o
        meta: tipo, fontes, candidatos da busca, recomendação). É o que o
        diálogo usa para "não entendi", "não era isso", "sim" e "e em...?".
        """
        anterior: dict[str, Any] = {"pergunta": None, "resposta": None}
        for m in reversed(self.banco.listar_mensagens(conversa_id)[-6:]):
            if m["papel"] == "assistente" and anterior["resposta"] is None:
                anterior["resposta"] = m
            elif m["papel"] == "usuario" and anterior["resposta"] is not None:
                # A pergunta "de verdade" é a que a resposta tratou (uma
                # continuação já reescrita fica no meta da resposta).
                meta = anterior["resposta"].get("meta") or {}
                anterior["pergunta"] = meta.get("entendida") or m["texto"]
                break
        return anterior


    def _pipeline(self, mensagem: str, busca: str, resposta: str, etapas: Etapas,
                  contexto: dict[str, Any] | None = None,
                  profundidade: int = 0) -> tuple[str, str, list[dict]]:
        """Executa as etapas e devolve (texto, tipo, fontes)."""
        contexto = contexto or {"pergunta": None, "resposta": None}
        cortesia = None
        if profundidade == 0:
            limpa = sem_cortesia(mensagem)
            if limpa != mensagem:
                cortesia, mensagem = mensagem, limpa
        # 1. Normalização ----------------------------------------------------
        consulta = self.linguagem.processar(mensagem)
        etapas.marcar("Normalização", {**consulta.como_dict(),
                                       **({"sem cortesia": mensagem} if cortesia else {})})

        # 2. Ensino explícito -------------------------------------------------
        # 1b. Atualização sob pedido (2.2): "verifique e atualize" ----------------
        pedido_atualizacao = _pedido_atualizacao(mensagem)
        if pedido_atualizacao:
            etapas.marcar("Atualização", {"pedido": pedido_atualizacao})
            return self._atualizar_pelo_chat(pedido_atualizacao == "aplicar"), "atualizacao", []

        # 1c. Confirmação de um "esquece…" (2.20) --------------------------
        if profundidade == 0:
            respondido = (self._confirmar_esquecer(mensagem, contexto, etapas)
                          or self._confirmar_guardar(mensagem, contexto, busca, resposta, etapas)
                          or self._escolha_pela_mensagem(mensagem, contexto, resposta, etapas))
            if respondido:
                return respondido

        ensino = self._ensino_explicito(mensagem)
        if ensino and ensino.get("cofre"):
            etapas.marcar("Ensino", {"cofre": ensino["cofre"]})
            return (("Para guardar em segredo, abra o cofre pelo botão abaixo: eu guardo em seguida."
                     if ensino["cofre"] == "abrir" else
                     "Para guardar em segredo, primeiro crie o seu cofre pelo botão abaixo: eu guardo em "
                     "seguida. Nada foi gravado ainda."), "cofre", [])
        if ensino and ensino.get("aviso"):
            return ensino["aviso"], "cofre", []
        if ensino:
            c = ensino["conhecimento"]
            etapas.marcar("Ensino", {"formato": ensino["formato"], "id": c["id"],
                                     **({"substituiu": ensino["substituiu"]}
                                        if ensino.get("substituiu") else {})})
            if protegido(c["conteudo"]):
                texto = (f"Guardei no cofre 🔒 a resposta de **{c['pergunta']}**. Ela só aparece com o "
                         "cofre aberto e não vai em exportações.")
                if ensino.get("substituiu"):
                    texto = "Atualizei! " + texto
            elif ensino.get("substituiu") and ensino["substituiu"] != c["conteudo"]:
                texto = (f"Atualizei! Sobre **{c['pergunta']}**, agora vou responder:\n\n"
                         f"{c['conteudo']}\n\n*Antes era: {ensino['substituiu']}*")
            elif ensino.get("novo"):
                texto = (f"Não tinha nada guardado sobre **{c['pergunta']}**; aprendi como novo:\n\n"
                         f"{c['conteudo']}")
            elif c["pergunta"]:
                texto = f"Aprendi! Quando perguntarem sobre **{c['pergunta']}**, vou responder:\n\n{c['conteudo']}"
                if memoria_chat.parece_sensivel(c["pergunta"]):
                    texto += ("\n\n*Parece sensível: diga **proteja isso** e eu guardo no cofre, cifrado "
                              "e fora das exportações.*")
            else:
                texto = f"Anotado! Guardei esta informação:\n\n{c['conteudo']}"
            return texto, "ensino", [self._fonte(c)]

        # 2a-. Raciocínio (2.24) ---------------------------------------------
        # Uma dúvida com várias partes, ou que conta um caso, é lida antes da
        # Ponte: "qual a diferença entre comparar datas e antes e depois, e qual
        # eu uso?" não é o comando "comparar datas" sem as datas.
        if profundidade == 0:
            respondido = (self._escolha_lembrada(mensagem, consulta, resposta, etapas)
                          or self._raciocinar(mensagem, contexto, busca, etapas))
            if respondido:
                return respondido

        # 2a-1. Conversa sobre o que a pessoa ensinou (2.31): "e a de água?", "vence dia 12?".
        if profundidade == 0 and not contexto.get("ferramenta"):
            respondido = self._conversa_pessoal(mensagem, contexto, busca, resposta, etapas)
            if respondido:
                return respondido

        # 2a0. Ponte Jano (modo ferramenta) ---------------------------------
        # "quanto é 7 mais 8" dentro de uma ferramenta vira uma ação dela.
        # Fora do modo ferramenta, esta etapa não existe.
        if profundidade == 0 and contexto.get("ferramenta") and not contexto.get("duvida"):
            respondido = self._ponte(mensagem, contexto, etapas)
            if respondido:
                return respondido

        # 2a1. Esquecer pelo chat (2.20) ------------------------------------
        # Depois da Ponte: "apaga o campo valor" dentro do JasperLivre é dela.
        if profundidade == 0:
            pedido_cofre = memoria_chat.pedido_cofre(mensagem)
            if pedido_cofre:
                return self._comando_cofre(*pedido_cofre, contexto, etapas)
            pedido_esquecer = memoria_chat.pedido_esquecer(mensagem)
            if pedido_esquecer:
                respondido = self._esquecer(*pedido_esquecer, contexto, etapas)
                if respondido:
                    return respondido

        # 2a. Revisão de texto (addon de norma) ------------------------------
        # "revise: ...", "o certo é exceção ou excessão?", "como se escreve
        # económico no Brasil?". Pedidos com "revise:" são sempre atendidos;
        # as perguntas curtas cedem a vez ao que o dono ensinou.
        pedido_revisao = revisao.interpretar(mensagem)
        if pedido_revisao:
            respondido = self._revisao(pedido_revisao, consulta, etapas)
            if respondido:
                return respondido

        # 2b. Dicionário ------------------------------------------------------
        # "como se diz aldeia em Guiné?", "o que é kota em Angola?"... Vem
        # antes das intenções porque "como se diz obrigado em Timor" não é um
        # agradecimento. Se o dono ensinou exatamente essa pergunta, vale a dele.
        pedido = self.dicionario.interpretar(mensagem, consulta.reescrito)
        if pedido:
            resposta_dic = self.dicionario.responder(pedido)
            etapas.marcar("Dicionário", {**pedido.como_dict(), "encontrou": bool(resposta_dic)})
            if resposta_dic and not self._dono_ensinou_exatamente(consulta):
                texto, verbetes = resposta_dic
                # A teia só no sentido direto ("o que é grana"): "como se diz X" já lista os lugares.
                texto, ligados = (self._teia_dos_verbetes(texto, verbetes, consulta, resposta)
                                  if pedido.sentido == "direto" else (texto, []))
                return texto, "conhecimento", [self._fonte(v) for v in [*verbetes, *ligados]]
            # Pedido claramente sobre a palavra ("sinônimos de vilarejo") que
            # nenhum dicionário tem: a busca comum acharia só textos que citam
            # "sinônimos" (2.3.1). Melhor dizer que não sabe.
            if not resposta_dic and pedido.lexico and not self._dono_ensinou_exatamente(consulta):
                return (f"Não encontrei *{pedido.termo}* nos dicionários instalados. "
                        "Os addons de gírias e expressões trazem as palavras de cada país; "
                        "se algum estiver desativado, ative-o e pergunte de novo."), "desconhecido", []

        # 2c. Diálogo (addon de diálogo) -------------------------------------
        # O QUE a pessoa faz com a frase: cumprimenta e pede algo, desabafa,
        # pede opinião, reage à resposta anterior, continua a pergunta.
        leitura = None
        if self.dialogo.ativo and profundidade < MAX_PROFUNDIDADE:
            respondido, leitura = self._dialogo(mensagem, consulta, busca, resposta, etapas,
                                                contexto, profundidade)
            if respondido:
                return respondido

        # 2d. Relato (2.30) ----------------------------------------------------
        # "a conta de luz vence dia 10": conta algo, não pergunta. Oferece para guardar.
        # Dentro de uma ferramenta, a frase é sobre ela.
        if profundidade == 0 and not contexto.get("ferramenta"):
            respondido = self._oferecer_guardar(mensagem, consulta, busca, etapas)
            if respondido:
                return respondido

        # 3. Interpretação ----------------------------------------------------
        self._treinar_classificador()
        # Atalho: se a mensagem é IGUAL a uma frase de exemplo, não há dúvida.
        exata = self._frases_exatas.get(" ".join(consulta.tokens))
        if exata:
            intencoes = [{"intencao": exata, "probabilidade": 1.0, "exata": True}]
        else:
            intencoes = self.classificador.classificar(corrigir_para_exemplos(
                consulta.tokens, consulta.radicais_todos, self._vocabulario_intencoes,
                self.linguagem.stopwords))
        entidades = extrair_entidades(mensagem)
        etapas.marcar("Interpretação", {"intencoes": intencoes[:4], "entidades": entidades})

        principal = intencoes[0] if intencoes else {"intencao": "desconhecida", "probabilidade": 0}

        # 4. Intenções sociais -----------------------------------------------
        # Só responde socialmente se a mensagem for curta e a intenção for
        # clara: probabilidade alta E bem à frente da segunda colocada.
        # Conta as palavras ESCRITAS (antes de expressões virarem uma palavra só).
        curta = len(consulta.normalizado.split()) <= MAX_TOKENS_SOCIAL
        segunda = intencoes[1]["probabilidade"] if len(intencoes) > 1 else 0.0
        clara = (principal["probabilidade"] >= PROBABILIDADE_MINIMA_SOCIAL
                 and principal["probabilidade"] >= MARGEM_MINIMA_SOCIAL * segunda)
        # Com o addon de compreensão: uma frase que COMEÇA como pergunta ("como
        # selecionar tudo no windows") e tem assunto não é cumprimento, mesmo
        # que o classificador ache ("tudo" lembra "tudo bem").
        analise = self.compreensao.analisar(consulta, mensagem) if self.compreensao.ativa else None
        self._assunto_definicao = (set(normalizar(analise.assunto).split())
                                   if analise and analise.tipo == "definicao" and analise.assunto
                                   else set())
        if analise and analise.tipo and analise.tipo != "pedido" and not principal.get("exata"):
            assunto = [t for t in consulta.tokens[analise.inicio_assunto:]
                       if t not in self.linguagem.stopwords]
            if len(assunto) >= 2:
                clara = False
        if analise and analise.necessidades:  # "tô com fome" pede algo, não cumprimenta
            clara = False
        # Pergunta sobre o próprio Aprendiz não é cumprimento ("como você se chama?").
        if clara and analise is not None and self.compreensao.autoconhecimento(consulta):
            clara = False
        # Assunto que a base conhece não é conversa social: "me fala de banco
        # de dados" pede o banco de dados, mesmo que o classificador ache que é
        # um pedido de ajuda. Vale para qualquer jeito de pedir, não só para os
        # gatilhos da compreensão.
        # O que o dono ensinou, basta uma palavra: "a que eu tenho alergia?" (2.31).
        if principal["intencao"] in INTENCOES_SOCIAIS and curta and clara and consulta.conteudo and any(
                (len(consulta.conteudo) >= 2 or not c.conhecimento.get("addon_id") and not principal.get("exata"))
                and self._bate_no_assunto(consulta, c.conhecimento)
                for c in self.buscar(consulta, busca)[1]):
            clara = False
            etapas.marcar("Assunto conhecido", {"palavras": ", ".join(consulta.conteudo),
                                                "intencao ignorada": principal["intencao"]})
        if principal["intencao"] in INTENCOES_SOCIAIS and curta and clara:
            texto = self.banco.resposta_padrao(principal["intencao"]) or "Certo!"
            etapas.marcar("Resposta social", {"intencao": principal["intencao"]})
            return texto, "social", []

        # "quero VER os clientes sem pedido" pede, não ensina (2.29): o classificador só
        # conhece o "quero" de "quero que você saiba". E o que a base sabe responder é
        # pergunta (2.30): "o que garante que ou grava tudo ou nada".
        if PADRAO_QUERO_ENSINAR.match(consulta.normalizado) or (
                principal["intencao"] == "ensinar" and principal["probabilidade"] >= 0.6
                and not PADRAO_QUERO_FAZER.match(consulta.normalizado)
                and not self.buscar(consulta, busca)[1]):
            etapas.marcar("Resposta social", {"intencao": "ensinar (formato não reconhecido)"})
            return MSG_FORMATO_ENSINO, "social", []

        # 4b. Compreensão (addon de compreensão) ------------------------------
        if analise is not None:
            sobre_mim = self.compreensao.autoconhecimento(consulta)
            dados = analise.como_dict()
            if sobre_mim:
                dados["sobre o Aprendiz"] = f"{sobre_mim['id']} ({sobre_mim['semelhanca']}%)"
            etapas.marcar("Compreensão", dados)
            if sobre_mim and not self._dono_ensinou_exatamente(consulta):
                texto = (resposta_dinamica(sobre_mim["funcao"], self)
                         if sobre_mim.get("funcao") else sobre_mim["resposta"])
                etapas.marcar("Resposta · Autoconhecimento", {"item": sobre_mim["id"]})
                return texto, "autoconhecimento", []

        # 4c. Sem assunto (addon de diálogo) --------------------------------
        # "consegue fazer isso?", "me explica?": só palavras de conversa. Buscar
        # "fazer" ou "explicar" na base só traria respostas sem relação.
        if leitura is not None and not self.dialogo.assunto_real(consulta.tokens) \
                and not self._dono_ensinou_exatamente(consulta):
            texto = self.dialogo.sem_assunto(mensagem)
            if texto:
                etapas.marcar("Diálogo · sem assunto", {"palavras": ", ".join(consulta.tokens)})
                return texto, "dialogo", []

        # 4d. Padrões de frase (2.0) -------------------------------------------
        # "quantos pedidos cada cliente fez" → agrupar e contar; "pedidos" e
        # "cliente" são o exemplo, não o assunto (core/padroes.py). Só troca a
        # pergunta se a reescrita achar resposta.
        # 2.5.1: a frase já corrigida ("quanots pedidos cada" → "quantos pedidos cada").
        rival: Candidato | None = None   # o que a pergunta original achava, se for outro e bom (2.30)
        frase = self.padroes.ler(consulta.reescrito or consulta.normalizado)
        if frase is not None:
            reescrita = self.linguagem.processar(frase.texto)
            _, achou, _ = self.buscar(reescrita, busca)
            # 2.7: a original vence se o 1º lugar dela é SOBRE uma palavra da
            # pergunta que o 1º da reescrita não tem. "os 3 primeiros
            # caracteres de uma STRING": "fatiar string" ganha de "limitar
            # resultados em sql", que o padrão "<n> primeiros" puxaria.
            fica = self._original_vence(consulta, achou, busca) if achou else None
            etapas.marcar("Padrão de frase", {**frase.como_dict(), "encontrou": len(achou),
                                              **({"ficou a original por": fica} if fica else {})})
            if achou and not fica:
                rival = self._rival(consulta, achou[0], busca)
                consulta = reescrita

        # 5. Busca -------------------------------------------------------------
        algoritmo_busca = BUSCAS[busca]
        candidatos, aceitos, limiar = self.buscar(consulta, busca)
        ids_aceitos = {c.id for c in aceitos}
        etapas.marcar(f"Busca · {algoritmo_busca.titulo}", {
            "limiar": limiar,
            "candidatos": [
                # "aceito" = passou de verdade (limiar, folgas e regra do
                # assunto), e não só "confiança ≥ limiar" (2.4, para o Monitor).
                {"id": c.id, "titulo": self._titulo(c.conhecimento),
                 "confianca": c.confianca, "pontuacao": c.pontuacao,
                 "aceito": c.id in ids_aceitos, "detalhes": c.detalhes}
                for c in candidatos
            ],
        })

        # 5b. Juntar e reinterpretar (1.0) ------------------------------------
        # "o que você sabe sobre o carro?" → tudo sobre carro, numa lista;
        # "qual a senha do wifi e o horário da farmácia?" → as duas respostas;
        # "quero fazer um bolo" → procura só o assunto ("bolo").
        if analise is not None and analise.tipo == "panorama" and analise.assunto:
            junto = self._panorama(analise.assunto, etapas)
            if junto:
                return junto
        inteira = consulta   # a pergunta antes de ser reduzida ao assunto
        composto = self._composto(mensagem, busca, etapas)
        if composto:
            return composto
        if not aceitos and analise is not None and analise.assunto:
            so_assunto = self._so_o_assunto(analise.assunto, enxugar=True)
            if so_assunto is not None and so_assunto.radicais != consulta.radicais:
                c2, a2, _ = self.buscar(so_assunto, busca)
                etapas.marcar("Busca · só o assunto", {
                    "assunto": " ".join(so_assunto.conteudo), "encontrou": len(a2)})
                if a2:
                    candidatos, aceitos, consulta = c2, a2, so_assunto

        # 5c. Fora de alcance (2.29) --------------------------------------------
        # "qual a previsão do tempo?" não pode virar "previsão" num fragmento de outro
        # assunto. Só cede para o que o dono ensinou ou para quem declara a pergunta toda.
        if aceitos and analise is not None and aceitos[0].conhecimento.get("addon_id") \
                and not self._declara_tudo(consulta, aceitos[0]) and self.compreensao.fora_de_alcance(consulta):
            aceitos = []
        # "qual a senha do cartão?" pergunta algo da pessoa: um addon não tem como saber (2.31).
        if aceitos and memoria_chat.pergunta_dado_pessoal(mensagem) \
                and aceitos[0].conhecimento.get("addon_id") and not self._declara_tudo(consulta, aceitos[0]):
            aceitos = [c for c in aceitos if not c.conhecimento.get("addon_id")]

        # 6. Modo estrito -----------------------------------------------------
        nota_sentido = ""
        if not aceitos and analise is not None:
            # 6a. Pedido que um assistente offline não atende?
            limite = self.compreensao.fora_de_alcance(consulta)
            if limite:
                etapas.marcar("Fora de alcance", {"tema": limite["tema"]})
                return limite["resposta"], "limite", []
            # 6b. Busca por sentido: palavras de significado próximo (vetores).
            trocas = self.compreensao.expandir(consulta)
            if trocas:
                ampliada = self.linguagem.processar(
                    " ".join([consulta.normalizado, *(t["para"] for t in trocas)]), corrigir=False)
                candidatos2, aceitos2, _ = self.buscar(ampliada, busca)
                etapas.marcar("Busca por sentido", {
                    "trocas": [f"{t['de']} → {t['para']} ({t['semelhanca']})" for t in trocas],
                    "encontrou": len(aceitos2)})
                # A troca precisa levar ao ASSUNTO de um conhecimento, não a uma
                # palavra solta no texto ("ganhou" → "trouxe" achava SQL).
                novas = [t["para"] for t in trocas]
                aceitos2 = [c for c in aceitos2
                            if any(self._parecida(n, self._assunto_declarado(c.conhecimento), False)
                                   for n in novas)]
                if aceitos2:
                    candidatos, aceitos, consulta = candidatos2, aceitos2, ampliada
                    usadas = {}
                    for t in trocas:
                        usadas.setdefault(t["de"], []).append(t["para"])
                    nota_sentido = ("*Não encontrei exatamente essas palavras; procurei pelo "
                                    "sentido (" + "; ".join(
                                        f"{de} → {', '.join(para)}" for de, para in usadas.items())
                                    + ").*\n\n")

        # Pergunta reflexiva ("qual o sentido da vida?"): só vale o que a base
        # traz se o conhecimento fala de TODAS as palavras do assunto ("sentido"
        # sozinho, numa regra de gramática, não responde ao sentido da vida).
        if aceitos and leitura and leitura.ato and leitura.ato["acao"] == "refletir" and not any(
                self.dialogo.cobre(self.dialogo.assunto_real(consulta.tokens),
                                   c.conhecimento.get("texto_busca") or "") for c in aceitos[:1]):
            aceitos = []
        if not aceitos and leitura and leitura.ato and leitura.ato["acao"] == "refletir":
            etapas.marcar("Diálogo · reflexão", {"ato": leitura.ato["id"]})
            return self.dialogo.texto(leitura.ato, mensagem, leitura.assunto), "dialogo", []

        # Dentro de uma ferramenta, o mais perto do addon dela vem antes do "não sei" (2.24).
        if not aceitos and contexto.get("ferramenta"):
            perto = self._o_mais_perto(mensagem, busca, etapas, so_o_certo=True)
            if perto:
                return perto

        if not aceitos:
            texto = MSG_NAO_SEI
            if analise and analise.tipo in FRASE_TIPO and analise.assunto:
                texto = (f"Entendi que você quer saber {FRASE_TIPO[analise.tipo]} "
                         f"**{analise.assunto}**, mas ainda não fui ensinado sobre isso. "
                         + MSG_NAO_SEI.split(". ", 1)[1])
            # Só sugere o que tem pelo menos uma palavra em comum com a pergunta:
            # "o que é um animal?" não deve sugerir "me empresta ou empresta-me".
            parecidos = [c for c in candidatos
                         if set(consulta.radicais)
                         & set((c.conhecimento.get("texto_busca") or "").split())
                         and self._cobre_palavra_forte(consulta, c)]
            if parecidos:
                opcoes = self._opcoes(parecidos) if profundidade == 0 else []
                sugestoes = self._oferecer(opcoes, etapas) if opcoes else "\n".join(
                    f"- {self._titulo(c.conhecimento)}" for c in parecidos[:3])
                texto += f"\n\nTalvez você esteja procurando algo parecido com:\n\n{sugestoes}"
            # 6c. Algum addon da loja oficial trata disso?
            rec = self.compreensao.recomendar(consulta, analise) if analise is not None else None
            if rec:
                if rec["acao"] == "ativar":
                    texto += (f"\n\nVocê tem o addon **{rec['nome']}** instalado, mas ele está "
                              "desativado. Ele deve saber responder isso: quer ativá-lo?")
                else:
                    texto += (f"\n\nNa loja oficial há um addon que trata disso: "
                              f"**{rec['nome']}** — {rec['descricao']}")
                etapas.meta["recomendacao"] = rec
                etapas.marcar("Recomendação de addon", {
                    "addon": rec["nome"], "ação": rec["acao"],
                    "palavras": ", ".join(rec["motivo"]) or "—", "pontuação": rec["pontuacao"]})
            etapas.marcar("Modo estrito", {"motivo": "nenhum candidato acima do limiar"})
            return texto, "desconhecido", []

        # 6b. Especificador que falta (2.7) -------------------------------------
        # "senha do BANCO" com só "senha do wifi" na base: o núcleo ("senha")
        # está no conhecimento, mas o que diferencia a pergunta ("banco") não.
        # Em vez de responder como se fosse a mesma coisa, avisa e mostra o
        # mais perto, marcado como "incerto" (o 👍/👎 nele ensina a busca).
        faltou = (self._especificador_ausente(mensagem, aceitos[0].conhecimento)
                  or self._outra_coisa(mensagem, aceitos[0].conhecimento))
        if faltou:
            etapas.marcar("Incerteza", {"faltou": faltou[1], "trecho": faltou[0],
                                        "conhecimento": self._titulo(aceitos[0].conhecimento)})
        # "tabela dinâmica no EXCEL" com só SQL na base (2.29): é outro programa.
        onde = None if faltou else self._onde_ausente(mensagem, consulta, aceitos[0])
        if onde:
            etapas.marcar("Incerteza", {"onde": onde, "conhecimento": self._titulo(aceitos[0].conhecimento)})
        # Achado só pelo sentido, a pergunta não tinha as palavras: também não é certeza (2.29).
        # Nem o achado só com parte da pergunta, nem quando a frase original levava a outro (2.30).
        duvida = not faltou and not onde and bool(aceitos[0].conhecimento.get("addon_id")) and (
            self._sem_certeza(consulta, aceitos[0], busca) or bool(nota_sentido) or rival is not None
            or (consulta is not inteira and not self._declara_tudo(inteira, aceitos[0])))
        if duvida:
            etapas.marcar("Incerteza", {"chance": aceitos[0].confianca,
                                        "conhecimento": self._titulo(aceitos[0].conhecimento)})
            # Em vez de apostar numa resposta, pergunta: "Você quis dizer…?" (2.29).
            escolhidos = [aceitos[0], *([rival] if rival else [])]
            opcoes = self._opcoes(candidatos, escolhidos) if profundidade == 0 else []
            if len(opcoes) > 1:
                return (nota_sentido + "Não tenho certeza do que você quer saber. Você quis dizer:\n\n"
                        + self._oferecer(opcoes, etapas)
                        + "\n\nEscolha uma opção ou responda com o número."), "incerto", [
                            self._fonte(d) for d in opcoes]

        # 7. Resposta ----------------------------------------------------------
        # Dicionário: se a pergunta é exatamente uma palavra com verbete, a
        # resposta junta TODOS os verbetes dessa palavra (ex.: "bué" em
        # Portugal e em Angola), um por parágrafo.
        verbetes = [c for c in aceitos if c.detalhes.get("verbete") == "palavra exata"]
        if verbetes and aceitos[0] in verbetes:
            etapas.marcar("Resposta · Dicionário", {"verbetes": len(verbetes)})
            docs = [c.conhecimento for c in verbetes]
            texto, ligados = self._teia_dos_verbetes(
                "\n\n".join(d["conteudo"] for d in docs), docs, consulta, resposta)
            return (nota_sentido + texto, "conhecimento",
                    [self._fonte(d) for d in [*docs, *ligados]])

        # Teia de porquês (2.0): o caminho a partir do melhor candidato.
        self.contexto.caminho = self.teia.percorrer(aceitos[0].conhecimento, consulta.radicais)
        if self.contexto.caminho is not None:
            etapas.marcar("Teia de porquês", self.contexto.caminho.explicacao())

        algoritmo_resposta = RESPOSTAS[resposta]
        gerada = algoritmo_resposta.responder(consulta, aceitos, self.contexto)
        etapas.marcar(f"Resposta · {algoritmo_resposta.titulo}", gerada.detalhes)

        por_id = {c.id: c.conhecimento for c in aceitos}
        if self.contexto.caminho is not None:   # fragmentos ligados pela teia também são fontes
            por_id.update({p.para["id"]: p.para for p in self.contexto.caminho.passos if p.para})
        fontes = [self._fonte(por_id[i]) for i in gerada.fontes if i in por_id]
        if faltou:
            aviso = (f"Não tenho nada sobre **{faltou[1]}**. O mais perto que tenho é sobre "
                     f"**{self._titulo(aceitos[0].conhecimento)}**:\n\n")
            return aviso + gerada.texto, "incerto", fontes
        if onde:
            aviso = (f"O que eu sei não fala de **{onde}**. O mais perto que tenho é sobre "
                     f"**{self._titulo(aceitos[0].conhecimento)}**:\n\n")
            return nota_sentido + aviso + gerada.texto, "incerto", fontes
        if duvida:
            aviso = ("Não tenho certeza de que é isto que você quer saber. O mais perto que tenho é sobre "
                     f"**{self._titulo(aceitos[0].conhecimento)}**:\n\n")
            return nota_sentido + aviso + gerada.texto, "incerto", fontes
        return nota_sentido + gerada.texto, "conhecimento", fontes

    def _sem_certeza(self, consulta: Any, topo: Candidato, busca: str) -> bool:
        """
        A resposta passou do limiar, mas é mais provável que esteja errada (2.29)?
        Só vale para a busca que dá uma chance de verdade (`limiar_seguro`, na
        Calibrada). Quem declarou a pergunta ou o assunto exato não é dúvida, nem
        o que o dono ensinou, que já tem o aviso do especificador que falta. Também
        não é quando o conhecimento declara tratar de TODAS as palavras da pergunta
        ("por que usar join?"): a nota é baixa só porque a pergunta é curta.
        """
        seguro = getattr(BUSCAS[busca], "limiar_seguro", None)
        return (seguro is not None and topo.confianca < seguro
                and bool(topo.conhecimento.get("addon_id"))
                and not self._assunto_exato_basta(consulta, topo) and not self._declara_tudo(consulta, topo))

    @staticmethod
    def _assunto_exato_basta(consulta: Any, topo: Candidato) -> bool:
        """
        O assunto exato que trouxe este conhecimento é pelo menos metade da pergunta
        (2.30)? "casas decimais" é pouco de "por que a divisão em c perde as casas
        decimais": pode ser só um detalhe dela.
        """
        assunto = topo.detalhes.get("assunto exato")
        return bool(assunto) and 2 * len(assunto.split()) >= len(set(consulta.conteudo))

    def _rival(self, consulta: Any, topo: Candidato, busca: str) -> Candidato | None:
        """
        O 1º lugar da pergunta ORIGINAL, quando o padrão de frase levou a outro
        conhecimento e os dois são bons (2.30): "tirar uma coluna da minha tabela" vira
        "apagar da tabela" (DELETE), mas a original achava o ALTER TABLE. Aí pergunta.
        """
        seguro = getattr(BUSCAS[busca], "limiar_seguro", None)
        if seguro is None or self._declara_tudo(consulta, topo):
            return None
        _, achou, _ = self.buscar(consulta, busca)
        return achou[0] if achou and achou[0].id != topo.id and achou[0].confianca >= seguro else None

    def _declara_tudo(self, consulta: Any, candidato: Candidato) -> bool:
        """O conhecimento declara (pergunta, variações, assuntos) tratar de todas as palavras da pergunta?"""
        if self._mesmas_palavras(consulta, candidato):
            return True
        declarado = self._assunto_declarado(candidato.conhecimento)
        palavras = [t for t in consulta.conteudo if len(t) >= 3]
        return bool(palavras) and all(self._parecida(t, declarado, self._tolera(t)) for t in palavras)

    def _original_vence(self, consulta: Any, achou_reescrita: list[Candidato],
                        busca: str) -> str | None:
        """
        Palavras da pergunta que estão no título do 1º lugar da busca ORIGINAL
        e não estão no título do 1º da reescrita (ou None se não há, ou se as
        duas buscas concordam). Ver o passo 4d do _pipeline.
        """
        _, achou, _ = self.buscar(consulta, busca)
        if not achou or achou[0].id == achou_reescrita[0].id:
            return None
        # 2.22: a original segue o assunto da conversa e a reescrita foi para outro
        # (depois de uma lista em Python, "pegar os 3 primeiros caracteres" é fatiar
        # string, e não o LIMIT do SQL que o padrão "<n> primeiros" puxa).
        if self._assunto_anterior and self._segue_a_conversa(achou[0].conhecimento) \
                and not self._segue_a_conversa(achou_reescrita[0].conhecimento) \
                and not self._nomeia_o_assunto(consulta, achou_reescrita[0].conhecimento):
            return "assunto da conversa"
        if achou[0].confianca <= achou_reescrita[0].confianca:
            return None

        def do_titulo(c: Candidato) -> set[str]:
            return set(self.linguagem.processar(self._titulo(c.conhecimento),
                                                corrigir=False).radicais)
        so_da_original = (set(consulta.radicais) & do_titulo(achou[0])) - do_titulo(achou_reescrita[0])
        return ", ".join(sorted(so_da_original)) or None

    # Preposições que ligam um núcleo ao que o especifica: "senha DO banco".
    _LIGA_ESPECIFICADOR = {"de", "do", "da", "dos", "das"}
    # Palavras que vêm depois da preposição mas não especificam nada.
    _NAO_ESPECIFICA = {"cada", "outro", "outra", "outros", "outras", "todo", "toda", "todos",
                       "todas", "mesmo", "mesma", "algum", "alguma", "qualquer", "nenhum", "nenhuma",
                       "varios", "varias", "muitos", "muitas",
                       # tempo: "sábado DE MANHÃ" diz quando, não qual
                       "manha", "tarde", "noite", "madrugada", "hoje", "ontem", "amanha"}

    # Preposições que dizem ONDE ou COM O QUÊ: "no excel", "em react", "com node", "pelo python".
    _LIGA_ONDE = frozenset({"no", "na", "nos", "nas", "em", "num", "numa", "com", "pelo", "pela"})

    def _onde_ausente(self, mensagem: str, consulta: Any, topo: Candidato) -> str | None:
        """
        O programa, a linguagem ou o lugar que a pergunta cita e de que o conhecimento
        do addon não fala em parte nenhuma (2.29): "regex em JAVASCRIPT" contra as
        expressões regulares do Python. Devolve a palavra, ou None.

        Só olha o que vem depois de _LIGA_ONDE: qualquer palavra que falta ("como TIRO
        os repetidos", "um TERRENO de 2 hectares") daria aviso demais. E a palavra que
        está em outro título do MESMO addon é assunto dele: "salvar uma versão no git"
        é respondido por "o que é commit", que não cita o git.
        """
        doc = topo.conhecimento
        if not doc.get("addon_id") or topo.detalhes.get("verbete") or self._mesmas_palavras(consulta, topo):
            return None
        tokens, vazias = self.linguagem.processar(mensagem).tokens, self.linguagem.stopwords
        fala = set(normalizar(doc.get("conteudo") or "").split()) | self._assunto_declarado(doc)
        fala.update((doc.get("texto_busca") or "").split())
        for i, (antes, onde) in enumerate(zip(tokens[1:], tokens[2:]), start=2):
            if antes not in self._LIGA_ONDE or onde in vazias or onde in self._NAO_ESPECIFICA \
                    or len(onde) < 3 or onde.isdigit() or self._parecida(onde, fala, self._tolera(onde)):
                continue
            if not self._parecida(onde, self._titulos_do_addon(doc["addon_id"]), self._tolera(onde)):
                return self._palavra_original(mensagem, onde, i, len(tokens))
        return None

    def _titulos_do_addon(self, addon_id: str) -> set[str]:
        """As palavras de todos os assuntos declarados de um addon. Refeito quando a base muda."""
        if getattr(self, "_titulos_versao", None) != self.banco.versao_conhecimento:
            self._titulos, self._titulos_versao = {}, self.banco.versao_conhecimento
        if addon_id not in self._titulos:
            self._titulos[addon_id] = set().union(*(
                self._assunto_declarado(d) for d in self.banco.conhecimentos_ativos()
                if d.get("addon_id") == addon_id))
        return self._titulos[addon_id]

    def _especificador_ausente(self, mensagem: str, doc: dict[str, Any]) -> tuple[str, str] | None:
        """
        Procura na pergunta um "núcleo + de/do/da + especificador" ("conta de
        água", "placa da moto") em que o NÚCLEO está no conhecimento escolhido
        e o ESPECIFICADOR não. Devolve (trecho, especificador) ou None.

        "senha do banco" contra "A senha do wifi é…": senha ✓, banco ✗ → aviso.
        "senha do wifi" contra o mesmo: os dois estão → None (responde normal).
        Compara radicais, já com sinônimos e correções; artigo entre a
        preposição e o especificador é pulado ("preço de UM produto").

        Fato do dono: vale sempre. Conhecimento de addon: só se o núcleo
        está no TÍTULO (o conhecimento é sobre ele). Num conteúdo didático, o
        exemplo da pergunta ("tabela de PRODUTOS") não precisa estar no texto;
        já "código do ALARME" contra "o que é código limpo" merece o aviso.
        """
        proc = self.linguagem.processar(mensagem)
        tokens, radicais = proc.tokens, proc.radicais_todos
        if len(tokens) != len(radicais):
            return None
        texto = f"{doc.get('pergunta') or ''} {doc['conteudo']}"
        do_doc = set(self.linguagem.processar(texto, corrigir=False).radicais_todos)
        do_doc.update((doc.get("texto_busca") or "").split())
        vazias = self.linguagem.stopwords
        titulo = None
        if doc.get("addon_id"):
            titulo = set(self.linguagem.processar(self._titulo(doc), corrigir=False).radicais_todos)
        for i, t in enumerate(tokens[1:-1], start=1):
            if t not in self._LIGA_ESPECIFICADOR or tokens[i - 1] in vazias:
                continue
            j = i + 1
            while j < len(tokens) - 1 and tokens[j] in vazias:
                j += 1
            esp = tokens[j]
            if esp in vazias or esp in self._NAO_ESPECIFICA or len(esp) < 3 or esp.isdigit():
                continue
            if titulo is not None and radicais[i - 1] not in titulo:
                continue
            if radicais[i - 1] in do_doc and radicais[j] not in do_doc:
                return (" ".join(tokens[i - 1:j + 1]), self._palavra_original(mensagem, esp, j, len(tokens)))
        return None

    # O que vem logo depois destas palavras é a coisa ou a pessoa da pergunta.
    _ANTES_DA_COISA = frozenset({"o", "a", "os", "as", "meu", "minha", "meus", "minhas", "nosso", "nossa"})
    # Perguntam o valor, não são a coisa: "qual O HORÁRIO da farmácia".
    _PEDE_VALOR = frozenset({"horario", "hora", "horas", "dia", "data", "valor", "preco", "nome", "numero", "tamanho",
                             "endereco", "lugar", "local", "cidade", "vencimento", "idade", "aniversario", "codigo",
                             "telefone", "senha", "que", "qual", "quem"})

    def _outra_coisa(self, mensagem: str, doc: dict[str, Any]) -> tuple[str, str] | None:
        """
        A pergunta é sobre uma coisa ou pessoa de que o fato do dono não fala (2.31)?
        "onde MINHA MÃE mora" contra "moro em Curitiba"; "que dia passa O LIXO" contra
        "o caminhão do gás passa na quarta". Devolve (trecho, palavra) ou None. Só para
        fatos com perguntas geradas (capacidades/perguntas.py): nelas, "dia" e "passa"
        já bastavam para parecer a mesma pergunta.
        """
        if doc.get("addon_id") or not lista_json(doc, "variacoes"):
            return None
        proc = self.linguagem.processar(mensagem)
        tokens = proc.tokens
        if len(tokens) != len(proc.radicais_todos):
            return None
        do_doc = set((doc.get("texto_busca") or "").split())
        palavras = set(normalizar(" ".join([doc.get("pergunta") or "", doc["conteudo"],
                                            *lista_json(doc, "variacoes")])).split())
        for i, (antes, t) in enumerate(zip(tokens, tokens[1:]), start=1):
            if antes not in self._ANTES_DA_COISA or t in self._PEDE_VALOR or len(t) < 3 or t in self.linguagem.stopwords:
                continue
            if proc.radicais_todos[i] not in do_doc and not self._parecida(t, palavras, self._tolera(t)):
                return f"{antes} {t}", self._palavra_original(mensagem, t, i, len(tokens))
        return None

    @staticmethod
    def _palavra_original(mensagem: str, token: str, posicao: int, total: int) -> str:
        """
        A palavra como o dono escreveu ("água"), a partir do token normalizado ("agua").
        Se a correção ou um sinônimo a trocou ("word" → "world", "celular" → "telefone"),
        vale a que está na mesma posição da frase (2.29).
        """
        palavras = re.findall(r"[\w-]+", mensagem)
        for palavra in palavras:
            if remover_acentos(palavra.lower()) == token:
                return palavra
        return palavras[posicao] if len(palavras) == total else token

    def _atualizar_pelo_chat(self, aplicar: bool) -> str:
        """Verifica (e, se pedido, aplica) as atualizações do app e dos addons oficiais."""
        from aprendiz.aplicativo.atualizacao import Atualizador, ErroAtualizacao
        atualizador = Atualizador(self) if self.atualizador is None else self.atualizador
        try:
            achado = atualizador.verificar()
        except ErroAtualizacao as erro:
            return f"{erro} Confira a internet e tente de novo."
        app, addons = achado["app"], achado["addons"]
        linhas = []
        if not aplicar:
            if addons:
                linhas.append("Addons com versão nova na loja oficial:")
                linhas += [f"- **{a['nome']}**: {a['de']} → {a['para']}" for a in addons]
            else:
                linhas.append("Seus addons estão em dia com a loja oficial.")
            linhas.append(f"\nAprendiz: você está na **{app['atual']}**"
                          + (f"; a última é a **{app['ultima']}**." if app["nova"] else ", a mais recente."))
            if addons or app["nova"]:
                linhas.append("\nDiga **atualize** para eu aplicar.")
            return "\n".join(linhas)
        if addons:
            linhas.append("Addons:")
            for r in atualizador.atualizar_addons():
                linhas.append(f"- **{r['nome']}** {r['de']} → {r['para']}: "
                              + ("atualizado." if r["ok"] else f"não atualizei ({r['erro']})."))
        else:
            linhas.append("Seus addons já estavam em dia.")
        if app["nova"]:
            r = atualizador.atualizar_app()
            linhas.append(f"\nAprendiz {app['atual']} → {app['ultima']}: {r['mensagem']}")
            if not r["ok"] and r.get("pagina"):
                linhas.append(f"Página da versão nova: {r['pagina']}")
        else:
            linhas.append(f"\nO Aprendiz já está na versão mais recente ({app['atual']}).")
        return "\n".join(linhas)

    def _teia_dos_verbetes(self, texto: str, verbetes: list[dict], consulta,
                           resposta: str) -> tuple[str, list[dict]]:
        """
        Na resposta Trabalhada, o dicionário também segue a teia (2.0): a mesma
        ideia em outras variedades ("equivale") e a mesma palavra com outro
        sentido ("diferente-de"). Só os elos diretos (um verbete não tem cadeia
        de causas, tem vizinhos), e nada que já esteja na resposta ou que venha
        de um addon desativado.
        """
        if resposta != "trabalhada":
            return texto, []
        presentes = {v["id"] for v in verbetes}
        # Uma frase por verbete e relação, com os elos juntos. Com mais de um
        # sentido ("mina": moça no Brasil, filho em São Tomé), cada frase diz de qual.
        por_relacao: dict[tuple[int, str], list[str]] = {}
        ligados = []
        for i, doc in enumerate(verbetes):
            caminho = self.teia.percorrer(doc, consulta.radicais)
            for passo in (caminho.usados if caminho else []):
                if (passo.nivel != 1 or not passo.texto or passo.cortado == "fora"
                        or (passo.para is not None and passo.para["id"] in presentes)):
                    continue
                elos = por_relacao.setdefault((i, passo.relacao), [])
                if len(elos) >= MAX_ELOS_VERBETE:
                    continue
                elos.append(passo.texto)
                if passo.para is not None:
                    presentes.add(passo.para["id"])
                    ligados.append(passo.para)
        sentidos = [(lista_json(v, "traducoes") or [""])[0] for v in verbetes]
        varios = len(set(sentidos)) > 1
        frases = []
        for (i, relacao), elos in por_relacao.items():
            if varios and relacao == "equivale" and sentidos[i]:
                frases.append(f"No sentido de {sentidos[i]}: " + "; ".join(elos) + ".")
            else:
                frases.append(self.contexto.expressao.dizer(relacao, "; ".join(elos)))
        if not frases:
            return texto, []
        return texto + "\n\n" + " ".join(frases), ligados


    # ================================================================ utilidades
    @staticmethod
    def _titulo(c: dict) -> str:
        texto = c["pergunta"] or c["conteudo"]
        return texto if len(texto) <= 70 else texto[:67] + "…"

    def _fonte(self, c: dict) -> dict:
        fonte = {"id": c["id"], "tipo": c["tipo"], "titulo": self._titulo(c),
                 "origem": c["origem"], "addon": None}
        if c.get("addon_id"):
            addon = self.banco.obter_addon(c["addon_id"])
            fonte["addon"] = addon["nome"] if addon else c["addon_id"]
        return fonte
