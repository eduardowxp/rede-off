# Sílica 3.1

Padrão desktop dos novos aplicativos. Python 3.10+, Qt 6 Widgets com PySide6 e estilo Fusion.
A biblioteca compartilhada fica em [silica3](silica3/). A [galeria](exemplo.py) usa os mesmos componentes dos aplicativos.

![Janela de referência](previa.png)

## Experimentar

Na pasta silica-3.0, prepare o ambiente uma vez.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

Abra a janela sempre que quiser.

```bash
python3 exemplo.py
```

Use a barra lateral ou o menu em janelas estreitas para alternar entre Serviços, Editor, Player, Formulário, Transferência e Aparência. Ligue e desligue os serviços simulados, digite uma nota e use Espaço no controle de reprodução. O editor começa opaco e as outras abas usam transparência. Ao clicar em ◐, sua escolha passa a valer em todas as abas e temas inclusive ao reabrir a galeria. Redimensione a janela e confira o foco com Tab. Tema, cor de destaque e opacidade são salvos por aplicativo.

## Efeito de fundo compartilhado

Abra Aparência na galeria ou use Ctrl+Alt+Shift+G na janela principal de qualquer aplicativo integrado. A opção vale para todos os aplicativos do usuário. Outras janelas do mesmo processo recebem a mudança imediatamente. Outros processos releem a opção ao voltar ao primeiro plano. A preferência fica em QSettings("Silica", "Effects"), chave "mode".

| Escolha | Resultado |
| --- | --- |
| Automático | Solicita Cristal quando o compositor anuncia suporte. Caso contrário usa Vidro. |
| Cristal | Solicita o desfoque da região da janela. Usa Vidro se o suporte estiver ausente. |
| Vidro | Transparência discreta sem pedir desfoque. |
| Sólido | Fundo opaco sem pedir desfoque. |
| Fosco | Usa uma miniatura desfocada do papel de parede do X11 sobre uma base opaca. |

No Cinnamon, escolha Fosco para simular o desfoque sem exibir o conteúdo das janelas atrás. A miniatura fica na memória do aplicativo. Para atualizar após trocar o papel de parede, selecione Fosco novamente. O auxiliar usa /usr/bin/python3, python3-xlib e python3-pil. Se a leitura falhar, o modo volta a Vidro. Ao distribuir, inclua silica3/wallpaper.py.

Automático e Cristal têm o mesmo resultado na implementação atual. O fundo opaco escolhido dentro do aplicativo sempre prevalece. Sólido não apaga a preferência de transparência de cada programa. O Heka preserva a imagem própria e seus controles locais. O desfoque da imagem é independente do compositor.

No X11, a biblioteca procura o proprietário da seleção do compositor e o anúncio de _KDE_NET_WM_BLUR_BEHIND_REGION na raiz ou em _NET_SUPPORTED. Isso verifica o anúncio, sem medir o resultado visual. Em Wayland nativo, a integração com o protocolo de desfoque ainda não está implementada e o padrão é Vidro.

Para novas janelas use Window. Em pinturas personalizadas chame `blur.apply(janela, area, raio, opaco)` antes de desenhar e passe `dense=blur.mode == "solid"` e `blurred=bool(blur.atom)` para glass. A galeria, Atlas, Thoth e Heka usam a biblioteca compartilhada. Ao distribuir a Galeria de Imagens e a Rede Off, sincronize também a cópia embarcada de silica3/glass.py.

## Conferir uma alteração em comum

```bash
python3 test_silica.py
SILICA_CAPTURAS=capturas .venv/bin/python -m unittest
QT_SCALE_FACTOR=1.5 SILICA_CAPTURAS=capturas-150 .venv/bin/python -m unittest
```

Os testes rodam sem abrir janelas no desktop. Verificam pintura, interação e dimensões. O segundo comando exporta 48 PNGs, com os dois temas, dois modos de opacidade e seis telas em 540 × 520 e 820 × 580. O terceiro repete em escala de 150%. Compare as imagens antes e depois em pastas diferentes, com a mesma fonte e versão do Qt. A comparação estética é manual. Verifique transparência sobre o papel de parede na galeria real. O compositor, fontes e decorações do sistema podem variar.

## Criar um aplicativo

No ambiente virtual de cada app, instale uma referência à mesma pasta. Substitua o caminho pelo local do projeto.

```bash
python -m pip install -e /caminho/para/silica-3.0
```

Salve o exemplo abaixo como main.py no app.

```python
from silica3 import Window, application, label, ServiceRow

app = application()
window = Window("Minha biblioteca")
window.resize(720, 500)
window.body.addWidget(label("Preferências", "title"))
row = ServiceRow("Modo offline", "Usar apenas arquivos locais")
window.body.addWidget(row)
window.body.addStretch()
window.show()
app.exec()
```

Conecte row.toggle.toggled à lógica do app. Se uma operação falhar, restaure o estado confirmado sem repetir a operação. Mantenha acesso à rede, arquivos e áudio no app.

Em desenvolvimento, edite o pacote central e reinicie os apps que o usam. Para distribuir, instale a versão testada sem -e e reconstrua os pacotes após atualizar. Apps antigos precisam ser integrados individualmente. Para projetos fora desta árvore, inclua a orientação abaixo no AGENTS.md deles e informe o caminho do pacote.

> Crie a interface em Python com PySide6 e Qt Widgets. Use o Sílica 3.0 compartilhado, application(), Window e os componentes da galeria. Leia o README do Sílica antes de implementar. Teste mudanças comuns na galeria e valide os fluxos específicos no aplicativo.

## Decisões visuais

- Use uma superfície grafite por janela, raio de 32 px e margem interna de 32 px. O painel reserva espaço externo para a sombra.
- Use múltiplos de 8 px para organizar o conteúdo. Reserve 16 px entre grupos e 8 px entre controles relacionados.
- Use label com title para o assunto da tela, heading para títulos de linha, body para texto e hint para informação auxiliar.
- Prefira Window(dense=True) para leitura. Use a transparência padrão para mídia e serviços.
- Destaque o estado ativo com texto e cor. Preserve o foco de teclado e nomes acessíveis. Evite empilhar cartões iluminados.
- Centralize estilos e componentes em silica3/components.py e silica3/__init__.py e pintura em silica3/glass.py. Ao criar um controle reutilizável, adicione um caso à galeria e um teste em test_silica.py.
- Em GTK, preserve a interface existente até planejar a migração. Separe a lógica do programa e substitua a camada visual por Qt Widgets gradualmente, por aplicativo.

A galeria cobre os componentes demonstrados. Ao alterar um fluxo específico, valide também esse fluxo no aplicativo correspondente.

## Regras de composição inspiradas no Rádio Pirata

### O que se mantém em todos os apps

1. **Uma superfície contínua.** Use Window sem barra nativa. Cabeçalho, conteúdo e rodapé compartilham o mesmo vidro. Separe grupos primeiro pelo espaço. Use linhas finas quando a leitura da lista exigir.
2. **Controles integrados.** O nome fica à esquerda. À direita vêm as ações da janela, com Fechar por último. Use window.header.addWidget(...) para inserir ações do aplicativo antes delas. Arraste pelo título ou área livre. Duplo clique maximiza ou restaura quando permitido. Bordas e cantos redimensionam pelo gerenciador do sistema.
3. **Um foco por tela.** Se o usuário olhar por dois segundos, deve reconhecer a tarefa principal. O título do aplicativo é secundário. Evite repetir o mesmo nome no cabeçalho e no conteúdo.
4. **Três níveis de atenção.** Destaque principal, conteúdo normal e informação auxiliar. Agrupe título de linha e texto no nível normal. Escolha tamanho ou peso para criar contraste antes de recorrer a cor, sombra e brilho.
5. **Ícones discretos.** No cabeçalho use traços de 1,5 px, símbolos de 12 a 16 px e alvo de 36 × 36 px. Preserve nome acessível, dica e foco de teclado. Mantenha texto quando o significado for ambíguo.
6. **Luz localizada.** Use reflexo suave na superfície externa. Uma capa pode tingir a área próxima. Em editor e listas, mantenha luz estável e neutra. Não ilumine uma linha inteira para indicar que um serviço está ligado.
7. **Estabilidade.** Alinhe ações recorrentes na mesma coluna. Reserve espaço para o maior rótulo. Evite deslocar controles ao mudar de estado. Concentre ações raras em um menu de opções.
8. **Estados completos.** Confira repouso, ponteiro, foco, pressionado, ativo e indisponível. Teste tela vazia, nomes longos, erro e carregamento quando aplicáveis. Explique como continuar ou tentar de novo. Evite animações decorativas contínuas.

### O que muda com a tarefa

| Programa | Foco | Ação mais acessível | Janela |
| --- | --- | --- | --- |
| Player | Capa e faixa atual | Reproduzir ou pausar | Pode trocar maximizar por modo compacto |
| Editor | Texto e cursor | Escrever e salvar | Maximizar e restaurar |
| Serviços | Nome e estado de cada serviço | Ligar ou desligar na própria linha | Maximizar em listas grandes |
| Diálogo curto | Decisão e consequência | Confirmar ou cancelar | Apenas fechar |

Use Window("Player", maximize=False) para omitir maximizar. Para um diálogo curto, use também minimize=False. Uma ação como modo compacto precisa de implementação no app. O fechamento usa close() para respeitar closeEvent e proteger alterações pendentes.

Na revisão manual, confira arraste, encaixe, bordas, restauração, Alt+F4 e navegação por Tab no desktop alvo. A movimentação e o redimensionamento dependem do suporte do gerenciador de janelas.

## Temas por janela

![Grafite e claro](temas.png)

O grafite é o padrão. Na galeria, use o sol para clarear e a lua para voltar ao grafite. O ícone ◐ alterna entre vidro e fundo totalmente opaco. Use window.set_dense(True) para bloquear o papel de parede e window.set_dense(False) para voltar ao vidro. A sombra externa e os cantos arredondados permanecem.

- `Window("Player")` mantém o grafite sem seletor.
- `Window("Notas", light=True, dense=True)` abre em modo claro para leitura.
- `Window("Notas", theme_switch=True)` oferece o seletor no cabeçalho.
- Para manter o cabeçalho livre, chame `window.set_light(True)` ou `window.set_light(False)` pelas preferências do app.

Sem app_id a escolha vale para a janela atual. Use as cores de texto da paleta Qt ao desenhar ícones próprios. Verifique contraste em ambos os temas antes de oferecer a troca.

## Preferências por aplicativo

```python
window = Window("Notas", app_id="notas", light=True, dense=True,
                theme_switch=True, opacity_switch=True)
```

Escolha um identificador fixo e exclusivo por programa. O Qt usa QSettings e no Linux normalmente grava em ~/.config/Silica/notas.conf. Os valores iniciais valem até a primeira escolha explícita de cada opção. Para trocar o padrão de uma tela respeitando a preferência, use window.apply_density_default(True). Para salvar uma escolha feita pelo usuário, use window.set_dense ou window.set_light. Os botões da janela já fazem isso. A galeria usa o identificador galeria.

## Galeria de componentes

![Formulário em tema claro](formulario.png)

Importe os controles diretamente de `silica3`. A janela fornece o tema. Os controles em [components.py](silica3/components.py) não dependem dos dados da galeria.

| Controle | Uso e verificação |
| --- | --- |
| Navigation e Choice | Na galeria, reduza a largura abaixo de 720 px. O menu substitui a lateral e mantém a seleção. Ambos usam índices iniciados em zero. |
| Field | Use search=True para incluir a ação de limpar. Filtre os serviços por nome e experimente uma busca sem resultados. |
| Switch e ServiceRow | Use toggled para acompanhar a mudança de estado. A linha inclui nome, descrição e interruptor. |
| Button e IconButton | Use primary=True em Button para a ação principal. Reserve IconButton para símbolos conhecidos com nome acessível. |
| Slider | Arraste o volume ou use as setas. O sinal valueChanged informa valores de 0 a 100. |
| Confirm | Clique em Restaurar. Escape cancela. Conecte accepted à operação e chame open(). |
| Notice | Aplique o formulário vazio para ver o erro. Com um nome, a confirmação desaparece após três segundos. |
| Progress | Inicie a transferência, simule uma falha e tente novamente. update_value() indica preparação e update_value(60) indica 60%. |

Exemplo para inserir em uma Window antes de chamar show().

```python
from silica3 import Button, Field, Notice

name = Field("Nome da coleção")
save = Button("Aplicar", primary=True)
notice = Notice()
window.body.addWidget(name)
window.body.addWidget(notice)
window.body.addWidget(save)

def apply_name():
    if not name.text().strip():
        notice.display("Informe um nome.", error=True)
        return
    window.setWindowTitle(name.text().strip())
    notice.display("Nome atualizado.", timeout=3000)

save.clicked.connect(apply_name)
```

A galeria não altera o volume do sistema, não envia arquivos e não salva os dados do formulário. As capturas cobrem as páginas em repouso. Confira também os menus abertos, os diálogos e os estados transitórios ao revisar a aparência.

## Cor de destaque

![Cores de destaque nos temas claro e escuro](cores.png)

Abra Aparência para comparar Ardósia (padrão), Grafite, Malva e Verde. O seletor altera a janela inteira. Um app pode definir o valor inicial com `Window("Notas", accent="Malva")` e aplicar a escolha do usuário com `window.set_accent("Grafite")`. Com app_id, o Sílica lembra a cor entre sessões. As mensagens de erro mantêm o vermelho.

## Sobreposição de janelas

O vidro usa cerca de 95% de opacidade na base quando o Qt detecta suporte a desfoque e 98% nos demais casos. O modo opaco continua em 100%.

![Comparação simulada sobre texto sem desfoque](sobreposicao.png)
