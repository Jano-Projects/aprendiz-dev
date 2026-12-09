"""
Medição de desempenho (2.21): as peças de ferramentas/medir.py que não
precisam da loja. A medição completa roda à mão (docs/referencia/desempenho.md).
"""

from __future__ import annotations

from ferramentas import medir


def test_pico_de_memoria_e_plausivel():
    assert 5 < medir.pico_memoria_mb() < 4096


def test_maquina_diz_nucleos():
    assert "núcleo" in medir.maquina()


def _resultado(**mudar) -> dict:
    r = {"instalar_s": 10.0, "banco_mb": 100.0, "abertura_s": 1.0, "primeira_ms": 400.0, "mediana_ms": 20.0,
         "p95_ms": 70.0, "maximo_ms": 300.0, "memoria_mb": 120.0, "memoria_instalar_mb": 340.0}
    return {**r, **mudar}


def test_relatorio_aponta_meta_estourada():
    texto, estouros = medir.relatorio(_resultado())
    assert not estouros and "ok" in texto
    _, estouros = medir.relatorio(_resultado(memoria_mb=medir.METAS["memoria_mb"] + 1))
    assert estouros == ["memória (uso)"]


def test_linha_de_registro_tem_todas_as_colunas():
    linha = medir.linha_de_registro(_resultado(), "calibrado")
    cabecalho = next(l for l in open("docs/referencia/desempenho.md", encoding="utf-8")
                     if l.startswith("| Data |"))
    assert linha.count("|") == cabecalho.count("|")
