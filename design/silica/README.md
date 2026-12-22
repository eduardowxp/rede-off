# Sílica 2.0

Biblioteca visual em PySide6 para a Rede Off e outros aplicativos desktop. A versão 2.0 adota o vidro grafite, o controle de reprodução sem aro e uma variante de leitura com menos transparência.

![Demonstração do Sílica 2.0 com vidro grafite e reprodução sem aro](silica-2.png)

## Usar em outro aplicativo

Copie [silica_ui.py](../../desktop/silica_ui.py) para a pasta do aplicativo. Ele depende de PySide6 e da biblioteca padrão do Python. Para experimentar os controles sem servidor, mpv ou arquivos de mídia, copie também [silica_demo.py](../../desktop/silica_demo.py). No diretório desses arquivos, execute

```bash
python3 -m pip install PySide6-Essentials
python3 silica_demo.py
```

O exemplo simula a passagem do tempo. Clique em reproduzir ou use Espaço com o botão em foco. Alterne a transparência para comparar as duas superfícies. Com [test_silica_ui.py](../../desktop/test_silica_ui.py) na mesma pasta, rode `python3 test_silica_ui.py` para conferir a instalação.

### Primeira janela

```python
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout
from silica_ui import GlassPanel, PlayPauseButton, SILVER, ui_font

app = QApplication([])
window = GlassPanel(dense=True)
window.setWindowTitle("Meu aplicativo")
layout = QVBoxLayout(window)
title = QLabel("Minha biblioteca")
title.setFont(ui_font(24))
title.setStyleSheet(f"color: {SILVER.name()}")
layout.addWidget(title)
button = PlayPauseButton()
button.clicked.connect(lambda: button.set_playing(not button.playing))
layout.addWidget(button)
window.show()
app.exec()
```

Em um reprodutor real, conecte o clique ao motor de mídia e chame `set_playing(tocando)` quando ele confirmar o novo estado. A biblioteca não instala temas globais nem muda as preferências do aplicativo.

## Componentes

| Componente | Uso |
| --- | --- |
| `GlassPanel()` | Janela com margens para sombra. Também aceita um widget pai. |
| `GlassPanel(dense=True)` | Adiciona uma base grafite de 80% de opacidade sob o vidro. Recomendada para leitura de listas e formulários. |
| `glass(p, rect, radius, dense=False)` | Superfície desenhada com QPainter em uma moldura própria. Reserve pelo menos 13 px nas laterais e 18 px embaixo para a sombra. |
| `Blur` | Desfoque opcional do compositor X11. Crie uma instância por janela. O vidro escurece se o recurso não estiver disponível. |
| `cover_tints(image)` e `album_light` | Extraem a luz da capa e a aplicam ao entorno. Calcule uma vez por imagem e passe `tints` e `cover_center` a `glass`. |
| `ui_font(size, weight)` e `Title` | Fonte Inter em pixels com substituição pelo Qt. Títulos longos deslizam quando ultrapassam o espaço reservado. |
| `PlayPauseButton` | Controle Qt de 58 × 58 px com teclado, nome acessível, dica e foco visível. |
| `draw_play_pause`, `draw_skip`, `slider` | Desenho em coordenadas lógicas. O aplicativo controla os gestos e as áreas de clique. Passe ao slider uma fração entre 0 e 1. |
| `animation` e `gradient` | Transições de valor e gradientes para componentes personalizados. |

## Direção visual

Use uma superfície contínua com reflexo suave no canto superior esquerdo. Preserve o espaço livre para arrastar a janela. Agrupe por alinhamento e proximidade. Em listas, destaque apenas o item ativo ou em foco.

| Elemento | Referência |
| --- | --- |
| Grafite profundo | `GRAPHITE` · #101113 |
| Texto principal, controles e progresso | `SILVER` · #EDF1F6 |
| Texto secundário | `SOFT` · #CBD3DB |
| Títulos e nomes de serviço | 30 px leve e 18 px regular |
| Play e pausa | 22 px, sem aro permanente. Fundo suave ao passar o ponteiro, escala de 90% ao pressionar. |
| Molduras | Raio de 30 px no painel, 40 px no player vertical e 58 px na cápsula. |

Preserve a nitidez e as cores originais de capas, páginas e vídeo. Deixe a cor da obra se dissipar no entorno. Sem arte, mantenha o grafite neutro. Use cor junto de texto para indicar estados. Confira contraste, navegação por teclado e recorte em fundos claros, escuros e detalhados, com e sem desfoque.

## Aplicação na Rede Off

**Rádio Pirata.** A capa quadrada ocupa o centro do player. Abaixo dela ficam o espectro, os metadados, o progresso linear e os controles. A biblioteca abre em 290 ms pelo lado com mais espaço. A iluminação muda em 720 ms. O título aguarda 1,6 s antes de deslizar. A tecla C alterna entre player e cápsula sem perder a posição.

Na cápsula, o anel da capa controla o progresso por clique ou arraste. A roda ajusta o volume em 5 pontos percentuais e restaura o som. O clique do meio alterna o silêncio. A porcentagem ocupa o lugar do artista por 1,8 s e o nome volta em 300 ms. O título permanece visível.

**Tubee.** Mantenha a superfície de vídeo preta e opaca. Use o mesmo ícone de reprodução da rádio e deixe a luz do pôster acompanhar a página da obra.

**Lêgal.** A capa ilumina apenas o cartão do livro. Preserve o fundo opaco do EPUB e as cores das páginas de PDF.

**Rede Off.** Use `dense=True` no painel. Reserve verde para disponibilidade, âmbar para serviços parados e vermelho para erros. Em janelas compactas, reúna a navegação em um seletor.

![Painel Rede Off com dados de demonstração](grafite.png)

## Migração da versão 1

O nome `CrystalButton` continua disponível como alias de `PlayPauseButton`. Para pintura manual, substitua o disco de cristal por `draw_play_pause(p, centro, tocando)`. Os estudos antigos da pasta `referencias` documentam a evolução do projeto. O acabamento e os controles atuais seguem a demonstração acima.
