# KOrreio — guia do projeto

App de desktop (Linux) para preparar e enviar ebooks pro Kindle: corrige e baixa
metadados + capa, organiza no Calibre e envia por cabo USB (padrão, qualquer Kindle)
ou SSH (Kindle com jailbreak). Serve para qualquer pessoa: nada desta máquina fixo no código; **offline-first** com busca online opcional. **Roda localmente — não é web.**

> App: **KOrreio** · app-id `io.github.fabiogomes95.KOrreio` · pacote Python `korreio`.

## Stack e ambiente
- **Python 3 + PySide6 (Qt6 Widgets)** — alvo **KDE Plasma 6** (`pyside6` do sistema). UI em `ui/` **desacoplada** da lógica pura em `core/` (sem Qt).
- Ferramentas externas do Calibre (já instaladas): `ebook-meta`, `ebook-convert`, `fetch-ebook-metadata`, `calibredb`.
- SSH via `ssh`/dropbear: **chave ed25519** (preferida), **senha como fallback**.
- Sem dependências além de PySide6, Pillow e ferramentas do Calibre. Tipagem clara, sem código morto.

## Kindle por SSH (com jailbreak)
- Padrões: porta 22, usuário `root`, pasta `/mnt/us/books`. IP por DHCP → descobrir na rede e lembrar o último.

## Regras funcionais
1. **Entrada:** arrastar na janela + botão "Escolher arquivos" + `.desktop` "Abrir com…". Sem watch-folder na v1.
2. **Formatos:** foco `epub`. `mobi`/`azw3` → converter pra `epub` (`ebook-convert`). `pdf` passa direto.
3. **Metadados (PT-BR prioritário):** título, autor, capa, **série (nome + número)** e **sinopse**. Busca no Apple Books Brasil (rápido, sinopse em português, capa grande); `fetch-ebook-metadata` é a reserva. Livro completo que a busca não contradiz vira `Pronto`; o resto o usuário **confere**. Sugestão nunca entra sozinha.
4. **Capa:** embutir compatível **EPUB 2 e 3**; redimensionar ≤ ~1200px de altura, JPEG ~85%.
5. **Calibre:** só via `calibredb`, na biblioteca que o próprio Calibre usa (editável; opcional) — **nunca tocar no `metadata.db`**. GUI aberto → aviso na `NoticeBar` (não bloqueante). Duplicado → `QMessageBox` (atualizar/pular) — só conflito real.
6. **Kindle:** a conexão é escolhida em Configurações. **USB** (`core/usb.py`): sem KOReader, converte para AZW3 em `documents` e grava a miniatura da capa; com KOReader, EPUB em `books` ou `documents`; depois, `Ejetar Kindle`. MTP não é suportado. **SSH** (`core/kindle.py`): EPUB em `/mnt/us/books`. Nos dois, **sanitizar nome pra FAT32** (remover `: ? * " < > |`). Auth por **chave ed25519**; senha `chmod 600` como fallback. Já existe lá → `QMessageBox` (sobrescrever/pular). Offline/dormindo → aviso na `NoticeBar`.
7. **Lote e layout adaptativo:** sem livros = só a área de arrastar-soltar (lateral/rodapé escondidos). Com 1+ livros = `QSplitter` (fila com status por item | conferência **Atual × Sugerido** + capa 2:3) + rodapé. **Nunca** sequência de popups. Checkboxes **"Adicionar no Calibre"** e **"Mandar pro Kindle"** ligados por padrão.
8. **Segurança:** sempre trabalhar em **cópia temporária** (`tempfile`); **nunca** alterar/apagar o original. Config em `~/.config/korreio/config.json` (**`chmod 600`**); chave privada idem.

## Interface
- **`DESIGN.md` é a fonte de verdade do visual:** paleta, estados, telas, medidas e textos. Leia antes de mexer em `ui/`.
- Cor, fonte e ícone só por `ui/theme.py`. Nenhum widget chama `setStyleSheet` nem usa HEX.
- `core/` nunca importa Qt nem `ui/`. Trabalho lento sai da thread da interface.
- `QMainWindow` com decoração do KWin. `QMessageBox` só para conflito real; aviso simples vai na `NoticeBar`.
- Mudou o visual: confira com `./run.sh --mock` (também `vazio` e `enviando`).

> As regras de UI web do `CLAUDE.md` global (Tailwind, `lucide-react`) não se aplicam aqui. O espírito
> continua: produto real, destaque por exceção.

## Não fazer
- Escrever no `metadata.db` do Calibre. Alterar/apagar o arquivo original. Usar cor
  ou fonte fora dos tokens. Aplicar sugestão da busca sem o usuário aceitar. `QMessageBox` pra aviso trivial.
  Adicionar coautoria de IA em commits/PRs/comentários.

## Rodar
- `./run.sh`. Ainda não há instalador nem pacote.

## Versões
- Toda mudança que quem usa percebe entra em `Não lançado`, no `CHANGELOG.md`, escrita para quem usa.
- Ao lançar: mover para a versão nova com a data, atualizar os links do fim, subir o número em `pyproject.toml` e `src/korreio/__init__.py`, enviar a tag `vX.Y.Z` e criar o Release com o texto do changelog.
- Repositório público: nada de IP, senha, caminho pessoal ou livro no Git.
