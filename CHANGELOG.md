# Mudanças

O que mudou em cada versão, da mais nova para a mais antiga. A numeração segue o [versionamento semântico](https://semver.org/lang/pt-BR/): enquanto o app está em 0.x, o número do meio sobe com novidades e o último, só com correções.

## [Não publicado]

### Corrigido
- A capa sugerida que você escolheu não se perde mais ao pedir outra capa e depois editar um campo.
- Uma queda de energia ao salvar não apaga mais as configurações.
- Ilustrador e tradutor de EPUB 3 não entram mais como autor.
- Dois livros da fila com o mesmo nome, diferentes só nas maiúsculas, não sobrescrevem um ao outro no Kindle.
- Envio por Wi-Fi que falha no meio não deixa mais um pedaço do arquivo ocupando o Kindle.
- Conexão interrompida durante a busca é tratada como falta de internet, e não como erro inesperado.
- `./run.sh livro.epub` encontra o arquivo de qualquer pasta.

## [0.1.0] - 2026-12-24

Primeira versão, só em código-fonte: ainda não há pacote nem instalador.

### Adicionado
- Fila de livros em EPUB, MOBI, AZW3 e PDF, com conferência de título, autor, série, sinopse e capa antes do envio.
- Busca em português no Apple Books, com o Google como reserva. A sugestão só entra se você aceitar.
- Envio pelo cabo USB: AZW3 no Kindle comum, EPUB no que tem KOReader. Ainda não testado num Kindle de verdade.
- Envio por Wi-Fi (SSH) para Kindle com jailbreak, com busca do aparelho na rede e chave opcional.
- Entrada opcional na biblioteca do Calibre.
- Pergunta antes de substituir um livro que já existe no Calibre ou no Kindle.

[Não publicado]: https://github.com/fabiogomes95/korreio/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/fabiogomes95/korreio/releases/tag/v0.1.0
