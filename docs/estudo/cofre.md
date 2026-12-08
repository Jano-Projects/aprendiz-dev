# Cofre: itens sensíveis cifrados (2.20)

O Aprendiz guarda tudo num arquivo SQLite (`aprendiz.db`). Sem o cofre, quem tivesse esse arquivo
leria tudo, inclusive a senha do wifi do exemplo do README. O cofre cifra o **conteúdo** do que o
dono marcar como sensível com uma senha que só ele sabe. O código fica em
`aprendiz/memoria/cofre.py`, e as frases do chat em `aprendiz/capacidades/memoria_chat.py`.

## Como usar

| Você faz | O que acontece |
|---|---|
| `aprenda em segredo que a senha do banco é …` · `segredo: o pin do cartão é …` | Guarda direto no cofre |
| `proteja isso` (logo depois de ensinar) · `proteja a senha do wifi` · `coloca … no cofre` | Leva um item que já existe para o cofre |
| `tira a senha do wifi do cofre` · `desproteja …` | Volta a ser texto comum |
| `fecha o cofre` · `abre o cofre` | Fecha na hora / mostra o botão de abrir |
| Ícone de cadeado na *Base de conhecimento* | O mesmo que proteger e tirar do cofre, item a item |

Ao ensinar algo cuja pergunta fala de senha, PIN, código, cartão, conta, token e afins, o Aprendiz
sugere guardar no cofre. Na primeira vez, o botão **Criar o cofre** pede a senha (duas vezes).

**A senha do cofre nunca é digitada no chat.** Tudo o que passa pelo chat fica gravado no
histórico; por isso a senha vai numa janela própria, direto para a rota `/api/cofre/abrir`.

## O que muda com o cofre fechado

- A pergunta continua sendo achada ("qual a senha do banco?"), mas a resposta diz que está
  protegida e mostra o botão **Abrir o cofre**. Depois de aberto, a pergunta é repetida sozinha.
- Ensinar em segredo não grava nada até o cofre abrir; depois, o ensino é repetido.
- O cofre **fecha sozinho** depois de 5 minutos sem uso, e ao fechar o Aprendiz.

## Onde o segredo nunca fica em texto puro

| Lugar | Como é protegido |
|---|---|
| Conteúdo do conhecimento | Cifrado (AES-GCM) |
| Índice de busca (FTS5) | Só a **pergunta** entra; o segredo não é indexado, então buscar pelo próprio valor não acha nada |
| Histórico do chat | A mensagem digitada e a resposta são gravadas com o valor trocado por `••••••`; só a tela ao vivo mostra o valor |
| Meta da resposta (Monitor) e título da conversa | Mesmo mascaramento |
| Exportação de addon | Itens do cofre nem aparecem na lista |
| Listas do chat (esquecer, proteger) | Aparecem pela pergunta, com 🔒 |

## A criptografia, passo a passo

1. **Derivar a chave.** A senha passa pelo **scrypt** com um **sal** aleatório de 16 bytes
   guardado no banco (`meta.cofre.sal`). O scrypt é uma função de derivação de chave "cara" de
   propósito: cada tentativa gasta tempo e memória (aqui, `N = 2^14`, cerca de 16 MB), o que torna
   lento adivinhar a senha por força bruta, mesmo com o arquivo na mão. O sal impede tabelas
   pré-calculadas: a mesma senha em dois bancos gera chaves diferentes. Saem 256 bits de chave,
   que vivem só na memória enquanto o cofre está aberto.
2. **Conferir a senha.** Ao criar, o cofre cifra uma frase conhecida (`meta.cofre.teste`). Ao
   abrir, se ela decifra, a senha está certa. A senha em si nunca é gravada.
3. **Cifrar.** **AES-GCM** (da biblioteca `cryptography`), com um *nonce* aleatório de 12 bytes
   por item. O GCM é *autenticado*: além de esconder o texto, detecta alteração. Um conteúdo mexido
   no arquivo não abre (vira "item corrompido") em vez de virar outro texto.
4. **Gravar.** `cofre:v1:` + base64 de (nonce + texto cifrado). O prefixo é o que marca um item
   como sensível: não há coluna nova no banco, e `protegido(conteudo)` só olha o começo.

Por que uma biblioteca e não código próprio: criptografia caseira costuma falhar em detalhes
(nonce repetido, comparação que vaza tempo, modo sem autenticação). A `cryptography` é auditada e
usada no mundo todo; aqui o estudo está em **como** ela é usada.

## Limites (o que o cofre não protege)

- O que está na tela, e quem usa o computador com o cofre aberto.
- **Senha do cofre esquecida = itens do cofre perdidos.** Não há recuperação, e é isso que os
  protege. *Esqueci a senha* na janela do cofre apaga o cofre e os itens dele (o resto da base
  fica), depois de digitar `APAGAR`.
- Valores muito curtos (menos de 3 caracteres) não são mascarados no histórico, para não trocar
  letras soltas de outras frases.
