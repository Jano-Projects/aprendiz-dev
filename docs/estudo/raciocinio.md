# Raciocínio: perguntas complexas

Desde a 2.24, dentro de uma ferramenta (Calculadora RTC, JasperLivre), o Aprendiz lê uma pergunta
comprida antes de procurar a resposta. Código: `aprendiz/capacidades/raciocinio.py` (a leitura),
`aprendiz/core/proximidade.py` (qual conhecimento é o mais perto) e
`aprendiz/core/assistente_raciocinio.py` (a busca das partes e a montagem).

## O problema

> Sou do Simples, vendo para empresas e quero saber se compensa recolher por fora em 2027, e o que
> muda na minha nota.

A busca comum vê um saco de palavras e devolve **um** texto. Aqui há um caso ("sou do Simples", "vendo
para empresas", "2027") e duas perguntas.

## As etapas

1. **Ler.** A mensagem é cortada em trechos, cada um com um papel: `fato` (o caso), `sintoma` (algo deu
   errado) ou `pergunta`. Uma pergunta sem assunto próprio ("o que eu faço?") é *vaga*: quem responde é o
   sintoma ou o fato.
2. **Guardar os dados do caso.** Anos e estados são lidos pelo motor; o resto (regime, cliente, produto...)
   o **addon** declara, com os jeitos de dizer. Os dados valem para as próximas perguntas da conversa.
3. **Separar dúvida de comando.** Só vai para a Ponte o que é dito quase como a ferramenta ensina. "Qual a
   diferença entre comparar datas e antes e depois?" é dúvida.
4. **Buscar cada parte.** A parte é comparada com cada jeito de perguntar do addon. Palavra rara pesa mais;
   palavra da mesma família ou de sentido próximo (vetores) casa valendo menos. A nota soma a busca de
   sempre: quando as duas concordam, há mais segurança. Uma parte que diz pouco usa o trecho anterior.
5. **Aplicar as regras do caso.** Uma regra do addon só vale se a pessoa contou **todas** as condições.
   Nada é suposto.
6. **Montar.** O que se entendeu do caso, a conclusão para ele, cada parte com a resposta breve, o próximo
   passo na tela e o que ficou sem resposta.

Cada frase vem de um addon ou do dono. O motor escolhe, liga e ordena; não escreve nada por conta própria.

## Quando não sabe

| Situação | Resposta |
|---|---|
| Uma das partes não tem resposta | Responde as outras e diz: *Não tenho nada sobre: "…"* |
| Nada passa da nota mínima, mas algo está perto | *Não tenho certeza de que entendi. O mais perto que tenho é…* (tipo `incerto`) |
| Nada perto | Diz que prefere não chutar e sugere perguntas (tipo `desconhecido`) |

## Como é medido

`tests/dados/raciocinio/casos.json` tem 170 perguntas. Confere-se o **assunto** das fontes, e não palavras
da resposta: uma resposta trocada pode conter a palavra certa. Uma resposta só conta como certa com todos
os assuntos pedidos e nenhum intruso.

| Conjunto | 2.23 + addon 1.2 | 2.24 + addon 2.0 |
|---|---|---|
| Calculadora, perguntas usadas no ajuste | 26 de 101 (45 trocadas) | 94 de 101 (nenhuma trocada) |
| Calculadora, inéditas | 4 de 12 (3 trocadas) | 5 de 12 (2 trocadas) |
| JasperLivre, perguntas usadas no ajuste | 3 de 13 (5 trocadas) | 9 de 13 (nenhuma trocada) |

Na 2.26, com o addon do JasperLivre 2.0 (linhas `B:`, `E:`, `S:`, `D:` e `C:`), o lote do JasperLivre passou a 57
perguntas: **51 certas, nenhuma trocada**.

**Leia a segunda linha.** A primeira mostra que o conjunto conhecido não piora entre versões; as inéditas
mostram o que esperar de uma pergunta com palavras que o addon ainda não tem. Na 2.24, o addon do
JasperLivre não mudou: o ganho da terceira linha é só do motor. O motor não entende o que
ninguém escreveu: o caminho para subir esse número é levar as perguntas reais que falharam para as linhas
`P:` do addon. Uma pergunta inédita usada para ajustar passa para o lote `ajuste`, e outra entra no lugar.
Desde a 2.25, o próprio Aprendiz anota as perguntas que ficaram sem resposta na ferramenta (veja
[Melhorar o addon](../guias/addons.md#melhorar-o-addon-com-as-perguntas-sem-resposta-225)).

## Escrever um addon para isso

Veja [Raciocínio no guia de addons](../guias/addons.md#raciocínio-224).
