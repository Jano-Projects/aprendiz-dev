"""
Corrigir uma resposta e o ajuste pessoal da busca Calibrada (2.6):
avaliações, retreino e voltar ao oficial.

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import json
from typing import Any
from aprendiz.algoritmos import BUSCAS
from aprendiz.algoritmos.busca import ajuste_pessoal, calibrado_pesos
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import agora as agora_iso
from aprendiz.memoria.cofre import protegido


class AjusteMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def corrigir(self, mensagem_id: str, resposta_correta: str) -> dict[str, Any]:
        """
        O dono corrigiu uma resposta: a pergunta original + a resposta certa
        viram um novo par pergunta/resposta. Assim o erro não se repete.
        """
        msg = self.banco.obter_mensagem(mensagem_id)
        if not msg or msg["papel"] != "assistente":
            raise ValueError("Mensagem não encontrada.")
        meta = msg["meta"] or {}
        pergunta = meta.get("pergunta")
        if not pergunta:
            raise ValueError("Não encontrei a pergunta original desta resposta.")

        # Se a resposta errada veio de um par pergunta/resposta cuja pergunta é
        # a mesma (ignorando acentos e maiúsculas), atualizamos esse par em vez
        # de criar um duplicado que "competiria" com ele na busca.
        alvo, sensivel = None, False
        chave = " ".join(self.linguagem.processar(pergunta, corrigir=False).radicais)
        for fonte in meta.get("fontes", []):
            c = self.banco.obter_conhecimento(fonte["id"])
            if c and c["pergunta"] and " ".join(
                    self.linguagem.processar(c["pergunta"], corrigir=False).radicais) == chave:
                alvo, sensivel = c["id"], protegido(c["conteudo"])   # do cofre, continua no cofre
                break

        c = self.ensinar(resposta_correta, pergunta=pergunta, origem="correcao", id=alvo,
                         sensivel=sensivel)
        # 2.6: a correção também ensina a busca: o novo era o certo e o que
        # tinha respondido (se era outro conhecimento) era o errado.
        self._avaliar_fonte(pergunta, c["id"], True, "correcao", treinar=False)
        fontes = meta.get("fontes") or []
        if fontes and fontes[0]["id"] != c["id"]:
            self._avaliar_fonte(pergunta, fontes[0]["id"], False, "correcao", treinar=False)
        self.ajustar_pessoal()
        meta["corrigida_por"] = c["id"]
        self.banco.atualizar_meta_mensagem(mensagem_id, meta)
        return c

    # ================================================================ AJUSTE PESSOAL (2.6)
    CHAVE_AJUSTE = ajuste_pessoal.CHAVE_META
    TREINAR_A_CADA = 5            # avaliações novas entre um treino e outro

    def avaliar(self, mensagem_id: str, util: bool) -> dict[str, Any]:
        """👍 / 👎 numa resposta: guarda o exemplo e, de tempos em tempos, treina."""
        msg = self.banco.obter_mensagem(mensagem_id)
        if not msg or msg["papel"] != "assistente":
            raise ValueError("Mensagem não encontrada.")
        meta = msg["meta"] or {}
        if meta.get("tipo") not in ("conhecimento", "incerto") or not meta.get("fontes") \
                or not meta.get("pergunta"):
            raise ValueError("Só dá para avaliar respostas que vieram de um conhecimento.")
        if meta["tipo"] == "incerto" and meta.get("opcoes"):
            raise ValueError("Escolha uma das opções: a escolha já me ensina.")
        self._avaliar_fonte(meta["pergunta"], meta["fontes"][0]["id"], util,
                            "util" if util else "nao_util", treinar=False)
        meta["avaliacao"] = "util" if util else "nao_util"
        if not util and meta.get("ferramenta"):    # 2.25: 👎 no modo ferramenta é pergunta mal respondida
            titulos = ", ".join(f.get("titulo", "") for f in meta["fontes"])
            if self._anotar_pendencias(meta, meta["ferramenta"],
                                       [("nao_ajudou", meta["pergunta"], f"respondeu: {titulos}")]):
                meta["pendencia"] = True
        self.banco.atualizar_meta_mensagem(mensagem_id, meta)
        self.ajustar_pessoal()
        return {"avaliacao": meta["avaliacao"], "ajuste": self.estado_ajuste()}

    def _avaliar_fonte(self, pergunta: str, conhecimento_id: str, certo: bool, origem: str,
                       treinar: bool = True) -> None:
        self.banco.registrar_avaliacao(pergunta, conhecimento_id, certo, origem)
        if not certo:     # a opção escolhida antes não serviu: não insiste nela (2.29)
            self.banco.esquecer_escolha(normalizar(pergunta))
        if treinar:
            self.ajustar_pessoal()

    def ajustar_pessoal(self, forcar: bool = False) -> dict[str, Any] | None:
        """
        Treina o ajuste pessoal quando há avaliações novas suficientes (ou
        sempre, com forcar). Grava no banco e passa a usar na hora.
        """
        contagem = self.banco.contar_avaliacoes()
        atual = self.contexto.modelo_calibrado or {}
        ultima = int(self.banco.obter_meta("calibrado.pessoal.ultima") or 0)
        novas = self._avaliacoes_desde(ultima)
        if not forcar and novas < self.TREINAR_A_CADA:
            return atual.get("pessoal")
        calibrado = BUSCAS["calibrado"]
        # A âncora é o ajuste de um addon ativo, se houver (2.6b): quem
        # instalou o ajuste de outra máquina continua a partir dele.
        de_addon = self._ajuste_de_addon()
        modelo = ajuste_pessoal.ajustar(
            self.banco.listar_avaliacoes(ajuste_pessoal.MAX_AVALIACOES),
            lambda pergunta: calibrado.sinais(self.linguagem.processar(pergunta), self.contexto),
            de_addon or calibrado_pesos.MODELO, agora_iso())
        self.banco.definir_meta("calibrado.pessoal.ultima", str(contagem["ultima"]))
        if modelo is None:
            return None
        modelo["pessoal"]["ancora"] = (de_addon or {}).get("pessoal", {}).get("addon") or "oficial"
        self.banco.definir_meta(self.CHAVE_AJUSTE, json.dumps(modelo, ensure_ascii=False))
        self.contexto.modelo_calibrado = modelo
        return modelo["pessoal"]

    def _avaliacoes_desde(self, ultima: int) -> int:
        return self.banco.contar_avaliacoes(desde=ultima)["total"]

    def _carregar_ajuste(self) -> None:
        """
        Escolhe o modelo da Calibrada em uso. Vale o primeiro que existir:
        o ajuste do DONO, o de um addon ativo (o mais novo) ou o oficial.
        Um ajuste que não serve mais ao modelo oficial é descartado.
        """
        # Treino oficial novo, com outros sinais: o ajuste antigo é ignorado.
        modelo = ajuste_pessoal.do_banco(self.banco, calibrado_pesos.MODELO)
        self.contexto.modelo_calibrado = modelo or self._ajuste_de_addon()

    def _ajuste_de_addon(self) -> dict[str, Any] | None:
        """O ajuste (ajuste.json) do addon ativo mais novo, já como modelo completo."""
        for addon_id, dados in reversed(self.banco.recursos_ativos("ajuste.json")):
            ajuste = json.loads(dados)
            modelo = {**calibrado_pesos.MODELO, "pesos": ajuste["pesos"], "vies": ajuste["vies"],
                      "pessoal": {**(ajuste.get("resumo") or {}), "addon": addon_id}}
            if ajuste_pessoal.compativel(modelo, calibrado_pesos.MODELO):
                return modelo
        return None

    def voltar_ao_oficial(self, apagar_avaliacoes: bool = False) -> dict[str, Any]:
        """Desliga o ajuste pessoal (a Calibrada volta aos pesos oficiais)."""
        self.banco.definir_meta(self.CHAVE_AJUSTE, "")
        self.banco.definir_meta("calibrado.pessoal.ultima",
                                str(self.banco.contar_avaliacoes()["ultima"]))
        if apagar_avaliacoes:
            self.banco.apagar_avaliacoes()
        self._carregar_ajuste()   # sobra o de um addon ativo, se houver
        return self.estado_ajuste()

    def estado_ajuste(self) -> dict[str, Any]:
        """Resumo para a tela: avaliações, se o ajuste está ativo e o que mudou."""
        contagem = self.banco.contar_avaliacoes()
        modelo = self.contexto.modelo_calibrado
        resumo = (modelo or {}).get("pessoal") or {}
        return {
            "avaliacoes": {k: contagem[k] for k in ("total", "certos", "errados")},
            # De quem é o ajuste em uso: "dono", o id de um addon ou None (oficial).
            "origem": (resumo.get("addon") or "dono") if modelo else None,
            "minimo": ajuste_pessoal.MIN_AVALIACOES,
            "treinar_a_cada": self.TREINAR_A_CADA,
            "ativo": bool(modelo),
            "resumo": (modelo or {}).get("pessoal"),
            "busca_em_uso": self.configuracoes.efetivas()["busca.padrao"]["valor"],
        }
