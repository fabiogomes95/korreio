# Design do KOrreio

Ferramenta de mesa para conferir livros e mandar ao Kindle: densa, silenciosa e escura. O comum fica discreto; cor só onde alguém precisa agir. É parente do io.legenda: mesma estrutura, paleta própria.

Os valores vivem em `src/korreio/ui/theme.py`. Este arquivo explica quando usar cada um.

## Cores

| Papel | Token | HEX | Uso |
| --- | --- | --- | --- |
| Fundo (60%) | `bg` | `#0F1012` | Janela, fila, interior dos campos |
| Superfície (30%) | `surface` | `#16181B` | Barra superior, conferência, rodapé |
| | `raised` | `#1E2025` | Linha selecionada ou sob o mouse, botão secundário |
| Linhas | `line` | `#26292E` | Divisórias de 1 px |
| | `line_strong` | `#6B717B` | Borda de campo e checkbox, tracejado, scrollbar |
| Texto | `text` | `#E4E6EA` | Conteúdo |
| | `text_muted` | `#A0A5AE` | Metadados, rótulos, placeholder, `Na fila` |
| | `text_disabled` | `#6B717B` | Só controle desativado |
| Acento (10%) | `accent` | `#D99B26` | Ver a regra abaixo |
| | `accent_hover` | `#E5AB3D` | Botão principal sob o mouse |
| | `accent_pressed` | `#BF8720` | Botão principal pressionado |
| | `on_accent` | `#16120A` | Texto e sinal sobre o acento |
| Estado | `ok` | `#86AD8E` | Só o ícone de `Pronto` e `No Kindle` |
| | `warning` | `#D99B26` | `Vale conferir`, `Sem capa`, `Já no Calibre` |
| | `danger` | `#DB7A72` | `Não deu certo`, `Remover`, `Cancelar` |
| | `danger_surface` | `#2A1B1B` | Fundo de ação destrutiva sob o mouse |
| | `danger_line` | `#74423F` | Borda de ação destrutiva |

**O âmbar tem dois papéis, separados pela forma.** Como acento, é preenchimento ou traço: botão `Enviar`, borda esquerda da linha selecionada, checkbox marcado e contorno de foco. Como alerta, é sempre ícone com texto. São dois tokens, para mudar um sem mexer no outro.

**Contraste.** Texto e cores de estado passam de 5,4:1 nas três superfícies (mínimo AA: 4,5:1). `line_strong` passa de 3:1, o mínimo para borda de campo. Texto sobre o acento: 7,7:1.

A v1 só tem tema escuro. A barra de título é do KWin e segue o tema do Plasma. O seletor de arquivos é o do KDE, mas abre dentro do app e herda estas cores.

## Tipografia

| Papel | Fonte | Uso |
| --- | --- | --- |
| Interface | Fonte geral do Plasma (hoje Inter) | Tudo que não é dado técnico |
| Mono | Fonte de largura fixa do Plasma (hoje JetBrains Mono) | `4,2 MB`, `MOBI → EPUB`, `192.168.1.42`, `672 × 953`, `2/3` |

- As duas vêm de `QFontDatabase.systemFont`, sem nome de fonte no código.
- `tnum` ligado também na fonte da interface, para números em frases e botões.
- Escala: título da tela vazia +4 pt, título do livro na conferência +2 pt, corpo no tamanho do sistema, metadados −1 pt. Pesos 400 e 600.
- Decimal com vírgula.

## Medidas

- Barra superior 48 px, linha da fila 52 px, botão 30 px, campo 32 px, rodapé 44 px, barra de status 26 px.
- Fila: 340 px, mínimo 260 px. Janela: 1040 × 780, mínimo 820 × 560.
- Capa: 140 × 210 px (2:3).
- Espaçamento em múltiplos de 4. Raio único de 5 px. Sem sombra e sem card dentro de card.

## Estados de um livro

| Estado | Ícone | Cor | Quando |
| --- | --- | --- | --- |
| `Na fila` | relógio, parado | apagado | Aguardando a vez |
| `Buscando`, `Convertendo`, `Enviando` | spinner | texto | Só com trabalho em andamento |
| `Pronto` | ✓ | ícone `ok`, texto apagado | Tem título, autor e capa, e a busca não contradiz; ou foi conferido |
| `Vale conferir` | ⚠ | `warning` | Falta dado, ou a sugestão difere do atual |
| `Sem capa` | ⚠ | `warning` | Só falta a capa |
| `Já no Calibre` | ⚠ | `warning` | Mesmo título e autor na biblioteca |
| `No Kindle` | ✓ | ícone `ok`, texto apagado | Envio confirmado pelo tamanho do arquivo |
| `No Calibre` | ✓ | ícone `ok`, texto apagado | Concluído com só esse destino marcado |
| `Não deu certo` | ✕ | `danger` | Motivo completo na conferência |

- `Enviar (N)` conta e envia só os `Pronto`.
- Um livro em `Vale conferir` vira `Pronto` pelo botão `Marcar como pronto`, na conferência.
- Sugestão nunca é aplicada sozinha: o valor atual vale até alguém aceitar ou editar.
- Busca sem resultado não é erro. Se o arquivo já tem os dados, o livro fica `Pronto`.
- PDF não exige capa.
- `Cancelar` termina o livro atual, para não deixar arquivo pela metade, e devolve os outros a `Pronto`.

## Telas

### Vazia

```
┌──────────────────────────────────────────────────────┐
│  ┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐  │
│           Arraste livros aqui para conferir          │
│  │         metadados e enviar ao Kindle           │  │
│             .epub · .mobi · .azw3 · .pdf             │
│  │              [ Escolher livros ]               │  │
│  └ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘  │
├──────────────────────────────────────────────────────┤
│ Calibre: pronto · Kindle: 192.168.1.42            ⚙  │
└──────────────────────────────────────────────────────┘
```

Sem barra superior, fila ou rodapé. `Escolher livros` é botão secundário: o preenchimento âmbar pertence ao `Enviar`.

### Com livros

```
┌──────────────────────────────────────────────────────┐
│ KOrreio · 3 livros, 1 para conferir                  │
│                  [+ Adicionar] [Rebuscar] [Enviar (1)]│
├────────────────────┬─────────────────────────────────┤
│▌O Alienista        │ Atual        Sugerida           │
│ Machado · EPUB ⚠   │ ┌──────┐     ┌──────┐           │
│ A Metamorfose      │ │ 2:3  │     │ 2:3  │           │
│ Kafka · EPUB   ✓   │ └──────┘     └──────┘           │
│ Dom Casmurro       │ (•) usar     ( ) usar  [Buscar  │
│ MOBI → EPUB    ✕   │ 672 × 953    800 × 1200  outra] │
│                    │ Título  [____________________]  │
│                    │         Sugerido: …     [Usar]  │
│                    │ Autor, Série, Nº, Sinopse       │
│                    │            [Marcar como pronto] │
├────────────────────┴─────────────────────────────────┤
│ [✓] Adicionar no Calibre  [✓] Mandar pro Kindle      │
├──────────────────────────────────────────────────────┤
│ Calibre: pronto · Kindle: 192.168.1.42            ⚙  │
└──────────────────────────────────────────────────────┘
```

## Componentes

- **Botão principal.** Só `Enviar (N)`. Sem livro pronto, fica desativado e sem número. Durante o envio, dá lugar a `Cancelar`, com texto e borda em `danger`.
- **Botão secundário.** `raised` com borda `line`.
- **Linha da fila.** Título e, embaixo, `Autor · EPUB · 2,4 MB`; status à direita. Selecionada: `raised` e 3 px de acento à esquerda. Texto longo é cortado com reticências e aparece inteiro na dica.
- **Campo.** Mostra o valor que vai valer. Se a sugestão difere, ela aparece embaixo com `Usar`; depois de aceita, o botão vira `Desfazer`.
- **Capa.** Uma opção por imagem, com resolução e tamanho em mono. Sem imagem: `Sem capa`, e a opção fica desativada.
- **Erro na conferência.** Primeira seção do painel: motivo completo e a saída da etapa que falhou: `Tentar de novo` (leitura ou conversão), `Tentar outra busca` ou `Enviar de novo`. Nas duas últimas, também `Editar manualmente`.
- **Faixa de aviso.** Abaixo da barra superior, some quando a causa some: `Calibre aberto. Feche para adicionar livros.`
- **Barra de status.** Por USB: `Kindle não conectado` ou `Kindle: conectado por USB`, com `Ejetar Kindle` só enquanto estiver montado. Por Wi-Fi: o IP ou `Kindle offline`.
- **Configurações.** `Enviar por`: `Cabo USB` ou `Wi-Fi (SSH)`; só aparecem os campos da opção escolhida.
- **Diálogo.** Só para conflito real: `Atualizar` (Calibre) ou `Sobrescrever` (Kindle), `Pular`, `Cancelar envio` e `Aplicar a todos`.
- **Ícones.** SVG de traço único em `ui/icons/`, tingidos pelo token. Sem emoji e sem dois significados para o mesmo ícone.

## Atalhos

| Tecla | Ação |
| --- | --- |
| `Ctrl+O` | Escolher livros |
| `Del` | Remover da fila, com o foco na fila; o arquivo original não é tocado |
| `Ctrl+Enter` | Enviar os prontos |

## Movimento

Só o spinner se mexe. Seleção, troca de painel e teclado não têm animação.

## Texto

- Curto e em português: `Pronto`, `Vale conferir`, `Buscando`, `Na fila`, `Não deu certo`, `Kindle offline`.
- Erro diz o que aconteceu e o que dá para fazer.
- Sem exclamação e sem frase promocional.

## Tokens em QSS

O estilo base é o Fusion, porque o Breeze ignora parte do QSS. `theme.py` guarda os tokens em Python, aplica uma `QPalette` e gera um único QSS para o app. Nenhum widget chama `setStyleSheet`.

```css
QMainWindow, QListView          { background: @bg; color: @text; }
#TopBar, #Review, #Footer       { background: @surface; }
#TopBar                         { border-bottom: 1px solid @line; }
QPushButton                     { background: @raised; border: 1px solid @line;
                                  border-radius: 5px; padding: 0 12px; min-height: 28px; }
QPushButton:hover               { border-color: @line_strong; }
QPushButton:disabled            { color: @text_disabled; }
QPushButton#Primary             { background: @accent; color: @on_accent; border: none; }
QPushButton#Primary:hover       { background: @accent_hover; }
QPushButton#Primary:pressed     { background: @accent_pressed; }
QPushButton#Primary:disabled    { background: @raised; color: @text_disabled; }
QPushButton[danger="true"]      { color: @danger; border-color: @danger_line; background: transparent; }
QPushButton[danger="true"]:hover{ background: @danger_surface; }
QLineEdit, QPlainTextEdit       { background: @bg; border: 1px solid @line_strong; border-radius: 5px; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: @accent; }
QCheckBox::indicator:checked    { background: @accent; border-color: @accent; }
QSplitter::handle               { background: @line; width: 1px; }
#DropArea                       { border: 1px dashed @line_strong; border-radius: 5px; }
```

## Pastas

```
src/korreio/
├── main.py              # QApplication, --mock
├── core/                # sem Qt
│   ├── models.py        # Book, Metadata, Status
│   ├── metadata.py      # ler, limpar, gravar
│   ├── search.py        # busca online: Apple Books, depois Google
│   ├── covers.py        # extrair, redimensionar
│   ├── proc.py          # programas externos
│   ├── convert.py       # MOBI/AZW3 → EPUB
│   ├── calibre.py       # calibredb
│   ├── kindle.py        # Wi-Fi: descobrir, chave SSH, enviar
│   ├── usb.py           # cabo: achar, montar, copiar, ejetar
│   ├── pipeline.py      # preparar, conferir destinos, entregar
│   └── config.py
└── ui/                  # só PySide6
    ├── theme.py         # tokens, QPalette, QSS, fontes
    ├── icons/           # SVG
    ├── main_window.py   # troca de tela, atalhos, barra de status
    ├── top_bar.py       # contagem, Adicionar, Rebuscar, Enviar/Cancelar
    ├── notice_bar.py    # faixa de aviso
    ├── settings_dialog.py  # Kindle e Calibre
    ├── conflict_dialog.py  # já existe no destino
    ├── tasks.py         # trabalho fora da thread da interface
    ├── engine.py        # ponte com o core, trocada na prévia
    ├── drop_area.py     # tela vazia
    ├── queue_list.py    # modelo e delegate da fila
    ├── review_pane.py   # conferência
    ├── cover_picker.py  # capa atual × sugerida
    ├── field_row.py     # campo com sugestão
    └── mock.py          # livros de prévia
```

`ui/` importa `core/`; `core/` nunca importa `ui/`.

## Prévia

- `./run.sh --mock vazio`: tela vazia.
- `./run.sh --mock`: 3 livros, um `Pronto`, um `Vale conferir` e um `Não deu certo`.
- `./run.sh --mock enviando`: um `Na fila`, um `Enviando` e um `No Kindle`, com `Cancelar` no topo.

A prévia não toca em Calibre, Kindle ou internet.

## Não entra

- Preto puro, roxo, azul neon, gradiente, sombra, vidro fosco, botão em pílula.
- Ícone gigante, contador de enfeite, botão sem função.
- Cor ou fonte fora dos tokens.
- `QMessageBox` para aviso simples.
