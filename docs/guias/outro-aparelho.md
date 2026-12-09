# Levar o Aprendiz para outro aparelho (2.21)

Em **Configurações → Levar para outro aparelho**:

1. **Exportar tudo** gera um arquivo `aprendiz-AAAA-MM-DD.aprendiz-backup` na pasta de downloads.
2. Leve o arquivo para o outro aparelho (pendrive, e-mail, nuvem).
3. Lá, em **Restaurar de uma cópia…**, escolha o arquivo. O Aprendiz mostra, lado a lado, o que vem
   na cópia e o que há no aparelho hoje; para trocar, digite `RESTAURAR`.

## O que vai na cópia

Tudo: o que você ensinou, as conversas, os addons instalados, as configurações, o ajuste pessoal da
busca Calibrada e o [cofre](../estudo/cofre.md). O cofre continua cifrado dentro da cópia e, no
outro aparelho, abre com **a mesma senha do cofre**.

## Senha da cópia

Marque **Proteger a cópia com senha** para cifrar o arquivo inteiro (AES-GCM, chave derivada da
senha pelo scrypt, como no cofre). Sem essa senha, o arquivo não abre em lugar nenhum. Sem senha, o
arquivo é um `.zip` comum: quem o tiver lê tudo o que não está no cofre. Use a senha sempre que o
arquivo passar por e-mail ou nuvem.

## Segurança ao restaurar

- **Restaurar substitui tudo** o que há no aparelho. Antes, uma cópia do banco atual vai para a
  pasta `backups/` (a mesma do *Resetar memória*); para desfazer, coloque essa cópia no lugar do
  `aprendiz.db` com o Aprendiz fechado.
- A cópia é conferida antes de qualquer troca: arquivo que não é cópia, senha errada, banco
  corrompido (`PRAGMA integrity_check`) e cópia feita por **versão mais nova** do Aprendiz são
  recusados sem mexer em nada. Uma cópia de versão mais antiga é atualizada pelas migrações de
  sempre.
- O cofre volta **fechado** depois de restaurar.

## Como funciona por dentro

`aprendiz/memoria/copia_completa.py`. O arquivo é um `.zip` com `manifesto.json` (versões,
data, contagens) e `aprendiz.db`, copiado pela API de backup do SQLite, que faz a cópia página por
página e de forma consistente, mesmo com o app em uso. Para restaurar, a mesma API roda ao
contrário, da cópia para a conexão aberta: o arquivo do banco continua o mesmo e só o conteúdo
muda, então o servidor não precisa reiniciar. Depois, `Assistente.recarregar()` refaz caches,
índices, addons de compreensão e o cofre a partir do banco novo.
