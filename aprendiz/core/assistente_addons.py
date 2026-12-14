"""
Addons: inspecionar, instalar, agrupar, ativar e remover pacotes e addons.

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

from typing import Any
from aprendiz.addons import pacote as pacotes
from aprendiz.algoritmos import BUSCAS, RESPOSTAS, titulo_curto
from aprendiz.core.comum import texto_indexado


class AddonsMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ================================================================ ADDONS
    def inspecionar_addon(self, dados: bytes) -> dict[str, Any]:
        """
        Lê e valida um .aprendiz SEM instalar: é o que a tela de confirmação
        mostra (origem, classificação, totais, dependências, versão do app).
        """
        pacote = pacotes.ler_pacote(dados)  # lança ErroAddon se for inválido
        instalados = {a["id"]: a for a in self.banco.listar_addons()}
        dependencias = []
        for dep in pacote.manifesto["dependencias"]:
            atual = instalados.get(dep["id"])
            if not atual:
                situacao = "ausente"
            elif pacotes.comparar_versoes(atual["versao"], dep["versao"]) < 0:
                situacao = "desatualizado"
            elif not atual["ativo"]:
                situacao = "desativado"
            else:
                situacao = "instalado"
            dependencias.append({**dep, "situacao": situacao,
                                 "versao_instalada": atual["versao"] if atual else None})
        # Configurações que o dono já definiu continuam valendo (dono > addon).
        do_dono = {k for k, v in self.configuracoes.efetivas().items() if v["origem"] == "dono"}
        resumo = pacotes.resumo(pacote)
        for item in resumo["configuracoes"]:
            item["dono_ja_definiu"] = item["chave"] in do_dono
        anterior = instalados.get(pacote.manifesto["id"])

        # Recomendação de algoritmos e o GRUPO de addons que pedem o mesmo padrão.
        chave = (pacotes.chave_de_grupo(pacote.manifesto, pacote.parametros)
                 or self._chaves_de_grupo(pacote.manifesto)[pacote.manifesto["id"]][0])
        grupo = next((g for g in self.grupos_de_addons() if g["chave"] == chave), None)
        rec = pacote.manifesto.get("recomendado")
        if rec:
            config = self.configuracoes.efetivas()
            em_uso = (config["busca.padrao"]["valor"], config["resposta.padrao"]["valor"])
            ativos_outro_padrao = [
                g["titulo"] for g in self.grupos_de_addons()
                if g["chave"] != chave and any(a["ativo"] for a in g["addons"])]
            resumo["recomendado"] = {
                **rec,
                "titulo_busca": self._titulo_algoritmo(BUSCAS, rec["busca"]),
                "titulo_resposta": self._titulo_algoritmo(RESPOSTAS, rec["resposta"]),
                "disponivel": rec["busca"] in BUSCAS and rec["resposta"] in RESPOSTAS,
                "ja_em_uso": em_uso == (rec["busca"], rec["resposta"]),
                "outros_padroes_ativos": ativos_outro_padrao,
            }
        else:
            resumo["recomendado"] = None
        resumo["grupo"] = {
            "chave": chave,
            "titulo": grupo["titulo"] if grupo else None,
            "inativos": [{"id": a["id"], "nome": a["nome"]} for a in (grupo["addons"] if grupo else [])
                         if not a["ativo"] and a["id"] != pacote.manifesto["id"]],
            "ativos": sum(1 for a in (grupo["addons"] if grupo else [])
                          if a["ativo"] and a["id"] != pacote.manifesto["id"]),
        } if chave else None
        return {**resumo, "dependencias": dependencias,
                "versao_anterior": anterior["versao"] if anterior else None}

    def inspecionar_pacote(self, dados: bytes) -> dict[str, Any]:
        """Um pacote de addons (2.2), SEM instalar: o que vem e o que já está instalado."""
        instalados = {a["id"]: a["versao"] for a in self.banco.listar_addons()}
        addons = []
        for nome, bruto in pacotes.ler_pacote_de_addons(dados):
            m = pacotes.ler_pacote(bruto).manifesto
            addons.append({"arquivo": nome, "id": m["id"], "nome": m["nome"], "versao": m["versao"],
                           "origem": m.get("origem"), "versao_anterior": instalados.get(m["id"])})
        return {"addons": addons}

    def instalar_pacote(self, dados: bytes) -> list[dict[str, Any]]:
        """Instala os addons de um pacote, na ordem; um que falhe não impede os outros."""
        resultado = []
        for nome, bruto in pacotes.ler_pacote_de_addons(dados):
            try:
                r = self.instalar_addon(bruto)
                resultado.append({"arquivo": nome, "ok": True, "nome": r["addon"]["nome"],
                                  "versao": r["addon"]["versao"],
                                  "versao_anterior": r.get("versao_anterior")})
            except pacotes.ErroAddon as erro:
                resultado.append({"arquivo": nome, "ok": False, "erro": str(erro)})
        return resultado

    def instalar_addon(self, dados: bytes) -> dict[str, Any]:
        """
        Lê, valida e instala um arquivo .aprendiz. Se um addon com o mesmo id
        já estiver instalado, ele é substituído (atualização).
        Devolve o addon instalado e, se for o caso, a versão anterior.
        """
        pacote = pacotes.ler_pacote(dados)  # lança ErroAddon se for inválido
        anterior = self.banco.obter_addon(pacote.manifesto["id"])

        conhecimentos = [
            {**k, "texto_busca": self.linguagem.processar(
                texto_indexado(k["pergunta"], k["conteudo"],
                               (k.get("variacoes") or []) + (k.get("teia") or {}).get("assuntos", [])),
                corrigir=False).texto_busca}
            for k in pacote.conhecimentos
        ]
        self.banco.instalar_addon(
            pacote.manifesto, conhecimentos, pacote.linguagem, pacote.hash,
            pacote.configuracoes,
            {"compreensao": pacote.compreensao, "lemas": pacote.lemas,
             "vetores": pacote.vetores, "norma": pacote.norma,
             "vocabulario": pacote.vocabulario, "ajuste": pacote.ajuste})
        self._carregar_ajuste()

        # Sinônimos/abreviações novos (ou removidos na atualização) mudam os
        # radicais de TODA a base, não só os do addon. Lemas e expressões de
        # um addon de compreensão também (a assinatura do índice detecta).
        self._garantir_indice(
            forcar=bool(pacote.linguagem or (anterior and anterior["total_linguagem"])))

        return {
            "addon": self.banco.obter_addon(pacote.manifesto["id"]),
            "versao_anterior": anterior["versao"] if anterior else None,
        }

    @staticmethod
    def _titulo_algoritmo(registro: dict, nome: str) -> str:
        return titulo_curto(registro, nome)

    def _chaves_de_grupo(self, extra: dict[str, Any] | None = None) -> dict[str, tuple[str | None, bool]]:
        """
        id → (chave do grupo, herdada?) de cada addon instalado (e de `extra`,
        o manifesto de um addon que ainda vai ser instalado).

        A chave PRÓPRIA vem da recomendação do addon (addons.chave_de_grupo).
        Addons de apoio não têm recomendação: compreensão, diálogo e vetores
        não trazem conhecimentos para testar, e personalização só muda a
        aparência. Eles HERDAM o grupo dos addons relacionados:

            1. os de que dependem e os que declaram em "complementa";
            2. se nenhum desses tiver grupo, os que dependem DELES.

        Vale a chave mais comum entre os relacionados. A herança se propaga:
        Vetores depende de Compreensão, que complementa os addons de
        português → os três ficam no grupo do português. Sem nenhum
        relacionado com grupo, o addon continua sem grupo (ex.: temas).
        """
        manifestos = {a["id"]: (a["manifesto"] or {}, self.banco.configuracoes_do_addon(a["id"]))
                      for a in self.banco.listar_addons()}
        if extra:
            manifestos[extra["id"]] = (extra, {})
        chaves = {i: pacotes.chave_de_grupo(m, p) for i, (m, p) in manifestos.items()}
        herdadas: set[str] = set()
        relacionados = {i: [r for r in pacotes.relacionados_do_grupo(m) if r in manifestos]
                        for i, (m, _) in manifestos.items()}
        dependentes: dict[str, list[str]] = {i: [] for i in manifestos}
        for i, rels in relacionados.items():
            for r in rels:
                dependentes[r].append(i)

        def mais_comum(ids: list[str]) -> str | None:
            contagem: dict[str, int] = {}
            for r in ids:
                if chaves.get(r):
                    contagem[chaves[r]] = contagem.get(chaves[r], 0) + 1
            return max(contagem, key=lambda c: (contagem[c], c)) if contagem else None

        mudou = True
        while mudou:  # cada volta resolve mais um "elo" (vetores → compreensão → português)
            mudou = False
            for i in manifestos:
                if chaves[i]:
                    continue
                chave = mais_comum(relacionados[i]) or mais_comum(dependentes[i])
                if chave:
                    chaves[i] = chave
                    herdadas.add(i)
                    mudou = True
        return {i: (chaves[i], i in herdadas) for i in manifestos}

    def grupos_de_addons(self) -> list[dict[str, Any]]:
        """
        Addons instalados agrupados pelo padrão de busca e resposta que pedem
        (ver _chaves_de_grupo). Addons sem grupo próprio nem herdado ficam
        num grupo à parte, com chave None. Cada grupo diz se o padrão dele
        está em uso.
        """
        config = self.configuracoes.efetivas()
        em_uso = f"{config['busca.padrao']['valor']}+{config['resposta.padrao']['valor']}"
        chaves = self._chaves_de_grupo()
        grupos: dict[str | None, dict[str, Any]] = {}
        for a in self.banco.listar_addons():
            chave, herdada = chaves[a["id"]]
            if chave not in grupos:
                busca, _, resposta = (chave or "+").partition("+")
                grupos[chave] = {
                    "chave": chave, "busca": busca or None, "resposta": resposta or None,
                    "titulo": (f"{self._titulo_algoritmo(BUSCAS, busca)} · "
                               f"{self._titulo_algoritmo(RESPOSTAS, resposta)}"
                               if chave else "Sem recomendação"),
                    "em_uso": chave == em_uso,
                    "addons": [],
                }
            grupos[chave]["addons"].append(
                {"id": a["id"], "nome": a["nome"], "ativo": bool(a["ativo"]), "apoio": herdada})
        # Grupos com recomendação primeiro (o em uso no topo); "sem recomendação" por último.
        return sorted(grupos.values(),
                      key=lambda g: (g["chave"] is None, not g["em_uso"], g["titulo"]))

    def definir_addons_ativos(self, ids: list[str], ativo: bool) -> int:
        """Ativa ou desativa vários addons de uma vez (reindexa uma vez só)."""
        existentes = {a["id"]: a for a in self.banco.listar_addons()}
        alterados = [i for i in ids if i in existentes and bool(existentes[i]["ativo"]) != ativo]
        for addon_id in alterados:
            self.banco.definir_addon_ativo(addon_id, ativo)
        self._garantir_indice(forcar=any(existentes[i]["total_linguagem"] for i in alterados))
        return len(alterados)

    def usar_padrao(self, busca: str, resposta: str) -> None:
        """Define (como escolha do dono) os algoritmos padrão de busca e resposta."""
        self.configuracoes.definir("busca.padrao", busca)
        self.configuracoes.definir("resposta.padrao", resposta)

    def definir_addon_ativo(self, addon_id: str, ativo: bool) -> dict[str, Any]:
        addon = self.banco.obter_addon(addon_id)
        if not addon:
            raise ValueError("Addon não encontrado.")
        self.banco.definir_addon_ativo(addon_id, ativo)
        self._garantir_indice(forcar=bool(addon["total_linguagem"]))
        self._carregar_ajuste()
        return self.banco.obter_addon(addon_id)

    def remover_addon(self, addon_id: str) -> bool:
        addon = self.banco.obter_addon(addon_id)
        if not addon:
            return False
        self.banco.remover_addon(addon_id)
        self._garantir_indice(forcar=bool(addon["total_linguagem"]))
        self._carregar_ajuste()
        return True
