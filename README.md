# KOrreio

App para Linux que arruma título, autor, capa e sinopse dos seus livros e manda para o Kindle, pelo cabo ou por Wi-Fi.

![Fila de livros com a conferência de capa e metadados](docs/tela.png)

*Tela com dados de exemplo.*

## O que faz

- Recebe EPUB, MOBI, AZW3 e PDF, um ou vários de uma vez.
- Busca título, autor, capa e sinopse em português e mostra ao lado do que já está no arquivo. Nada é trocado sem você aceitar.
- Avisa quais livros vale conferir. O que já está completo segue direto.
- Guarda na sua biblioteca do Calibre, se você quiser.
- Quando o livro já existe no destino, pergunta se é para substituir ou pular.

O arquivo original nunca é alterado: o app trabalha numa cópia.

## Como o livro chega ao Kindle

Em Configurações, escolha `Enviar por`:

**Cabo USB** (padrão). Para Kindle que aparece como disco no computador.

| Kindle | Formato | Pasta |
| --- | --- | --- |
| Comum | AZW3, com a capa para a estante | `documents` |
| Com KOReader | EPUB | `books`, se existir, ou `documents` |

No fim, clique em `Ejetar Kindle` antes de tirar o cabo.

**Wi-Fi (SSH)**. Para Kindle com jailbreak, KOReader e SSH ligado. O app procura o aparelho na rede e pode instalar uma chave para não depender da senha.

## Rodar

Ainda não há pacote nem instalador. Você precisa de:

- Python 3.11 ou mais novo, PySide6 6.7 ou mais novo e Pillow
- [Calibre](https://calibre-ebook.com/), que faz a conversão e grava os metadados
- `udisks2`, para o cabo, e OpenSSH, para o Wi-Fi

No Arch, CachyOS e Manjaro:

```sh
sudo pacman -S --needed pyside6 python-pillow calibre udisks2 openssh
git clone https://github.com/fabiogomes95/korreio.git
cd korreio
./run.sh
```

## Desenvolver

A prévia usa dados de exemplo e não toca em Calibre, Kindle nem internet:

```sh
./run.sh --mock            # três livros
./run.sh --mock vazio
./run.sh --mock enviando
```

`core/` tem a lógica, sem Qt; `ui/` tem a interface. O visual está descrito em [DESIGN.md](DESIGN.md).

## Limites

- O envio pelo cabo é novo e ainda não foi testado num Kindle de verdade. Se testar, conte como foi numa issue.
- Kindles mais novos, que usam MTP e não aparecem como disco, não funcionam pelo cabo.
- A busca envia título e autor ao Apple Books e, quando ele não acha, ao Google.
- A série quase nunca vem na busca. Preencha à mão.
- Livros com proteção (DRM) não são convertidos.
- Feche o Calibre antes de adicionar livros à biblioteca. Ele não aceita os dois ao mesmo tempo.
- No Wi-Fi, a identidade do aparelho não é conferida. Use só na sua rede.

## Situação

Em desenvolvimento, só para Linux e só em português. O que mudou em cada versão está no [CHANGELOG](CHANGELOG.md). Achou um problema? Abra uma issue dizendo o que aconteceu, o formato do livro e o modelo do Kindle. Não anexe livros.

KOrreio não tem ligação com a Amazon, o Calibre ou o KOReader.

## Licença

[GPL-3.0](LICENSE). Você pode usar, estudar, mudar e distribuir. Quem distribuir uma versão modificada precisa liberar o código dela também.
