# Desempenho em máquina fraca (2.21)

O Aprendiz promete rodar "até em máquina muito limitada". `ferramentas/medir.py` transforma isso
em números, sempre com o mesmo cenário: os addons da homologação instalados e as 249 perguntas
dela.

```
python ferramentas/medir.py ../aprendiz-addons              # mede e compara com as metas
python ferramentas/medir.py ../aprendiz-addons --registro   # + a linha para a tabela abaixo
python ferramentas/medir.py ../aprendiz-addons --estrito    # sai com erro se uma meta estourar
```

## O que é medido

| Medida | Como | Meta |
|---|---|---|
| Instalar addons | Os addons da homologação, do zero | (informativo) |
| Banco | Tamanho do `aprendiz.db` depois disso | (informativo) |
| Abertura | De lançar o processo até a API e o assistente prontos (a melhor de 3; a janela fica de fora) | ≤ 6 s |
| 1ª resposta | A primeira pergunta depois de abrir, com os caches vazios | ≤ 1,5 s |
| Resposta (mediana / p95) | Tempo por pergunta nas 249 | ≤ 150 ms / ≤ 600 ms |
| Memória (uso) | Pico de RAM do processo que abre e responde as 249 | ≤ 300 MB |
| Memória (instalando) | Pico de quem instala os addons | (informativo) |

As metas valem para a **máquina de referência**: 1 núcleo e 2 GB de RAM. Elas foram escolhidas para
o Aprendiz caber, folgado, num computador antigo com o sistema e o navegador abertos. Mudar uma meta
é uma decisão de projeto: o motivo vai no CHANGELOG.

### Por que a memória é lida do `/proc` no Linux

O `getrusage().ru_maxrss` atravessa o `exec`: o processo filho herdaria o pico do pai (que acabou de
instalar os addons) e mediria memória que não é dele. Por isso, no Linux, o pico vem do `VmHWM`
de `/proc/self/status`, que começa do zero em cada processo. No Windows, vem de
`GetProcessMemoryInfo` (`PeakWorkingSetSize`).

## Montar a máquina de referência no VirtualBox

Na VM desligada, em *Configurações*:

1. *Sistema → Placa-mãe*: **2048 MB** de memória.
2. *Sistema → Processador*: **1** CPU e *Limite de execução* em **50%** (simula um processador antigo).
3. Ligue a VM e rode `python ferramentas/medir.py ../aprendiz-addons --registro`.

Volte às configurações normais depois. Uma VM com mais recursos também pode registrar: a coluna
*Máquina* diz em quais condições foi medido.

## Registro

Cada versão MENOR é medida pelo menos uma vez na máquina de referência (Debian, Fedora, Ubuntu ou
Windows, revezando). Cole a linha que o `--registro` imprime.

| Data | Versão | Sistema | Máquina | Python | Busca | Instalar addons | Abertura | 1ª resposta | Resposta (mediana / p95) | Memória (uso) | Banco |
|---|---|---|---|---|---|---|---|---|---|---|---|
