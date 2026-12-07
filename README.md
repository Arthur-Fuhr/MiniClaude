# MiniClaude

Um cubinho de mesa (ESP32 + OLED 0,96" + botão + buzzer + LED RGB) que mostra o uso do **Claude Code** e apita quando o Claude termina ou quando está esperando você.

## Montar

Siga [docs/wiring.md](docs/wiring.md).

## Gravar o firmware

```powershell
pip install platformio
cd firmware
pio run -t upload
```

## Programa do PC

### Jeito fácil: instalador

1. Gere o instalador: `powershell -ExecutionPolicy Bypass -File packaging\build.ps1` (precisa de `pip install -e "pc[build]"` e do Inno Setup 6).
2. Abra `packaging\Output\MiniClaude-Setup.exe` **pelo Explorador de Arquivos** (não pelo terminal do app do Claude, que tem uma pasta AppData virtual). Não precisa de administrador.
3. Ele instala em `%LOCALAPPDATA%\Programs\MiniClaude`, liga os ganchos do Claude Code, liga "Iniciar com o Windows" e abre o ícone na bandeja.
4. Na primeira vez que o aparelho é plugado aparece a janela **Conectar à sua conta do Claude?**. Se ainda não houver login, ela abre `claude auth login`.

Configuração e log ficam em `%APPDATA%\MiniClaude`. Para remover: Configurações do Windows → Aplicativos → MiniClaude (remove ganchos e início automático também).

### Linux

```bash
bash packaging/linux/install.sh
```

- Instala só pro seu usuário em `~/.local/share/MiniClaude` (atalho no menu de aplicativos e comando `miniclaude` em `~/.local/bin`), liga os ganchos do Claude Code e o início automático (`~/.config/autostart`).
- Pede o `sudo` só se faltar algo: os pacotes `python3-venv`, `python3-tk`, `python3-gi` e `gir1.2-ayatanaappindicator3-0.1` (ícone perto do relógio), e pra pôr você no grupo `dialout` (porta USB). Nesse caso, saia da sessão e entre de novo.
- No GNOME o ícone precisa da extensão AppIndicator (já vem no Ubuntu e no Zorin).
- Se o aparelho não conectar no Ubuntu, o `brltty` pode estar pegando a porta do CH340: `sudo apt remove brltty`.
- Música usa o MPRIS (Spotify, Firefox, Chrome, VLC...); temperatura da CPU vem dos sensores do kernel; CS2 acha a Steam normal, Flatpak ou Snap; Discord usa o socket local (`discord-ipc-0`).

Configuração e log ficam em `~/.config/MiniClaude`. Para remover: `bash packaging/linux/uninstall.sh`.

### Atualizações automáticas

- O programa do PC confere a última release do GitHub 1 min depois de abrir e a cada 6 h (ou na bandeja: **Procurar atualizações**). Versão nova: baixa o instalador e instala sozinho; ele fecha e abre o MiniClaude de novo.
- Ao plugar o aparelho, o PC pergunta a versão do firmware. Se for mais velha que a da release, ou se o aparelho não responder (ESP32 vazio), baixa o firmware da release e grava pela própria USB.
- A versão fica no arquivo `VERSION` (vale pro programa, firmware e instalador).

### Lançar uma versão

Guia completo: [docs/releases.md](docs/releases.md). Resumo:

```bash
cd ~/Documentos/GitHub/MiniClaude
echo 0.6.0 > VERSION   # e o mesmo número em pc/miniclaude/__init__.py
git commit -am "chore: versao 0.6.0"
git tag v0.6.0
git push origin main v0.6.0
```

### Pelo terminal (desenvolvimento)

```powershell
pip install -e pc
python -m miniclaude install-hooks      # liga os avisos do Claude Code (faz backup do settings.json)
python -m miniclaude run --connect-account  # pergunta se pode usar seu login do Claude pro limite do plano
python -m miniclaude run                # deixa rodando
```

- Testar só o aparelho, sem o Claude: `python -m miniclaude fake-sender`.
- Remover os ganchos: `python -m miniclaude install-hooks --uninstall`.

## Botão

Um botão só, com a mesma regra em todo lugar: **clique** = próxima coisa; **segurar 1,5 s** = escolher. Quando não tem nada pra escolher, **segurar volta** pro menu de apps. Todo aperto dá um bipe curto (o único som do aparelho).

### Menu de apps (tela inicial)

- Um app por vez, com ícone e nome. As bolinhas na faixa de cima mostram em qual app você está.
- **Clique**: passa pro próximo app. **Segurar**: abre o app.
- **Segurar 3 s** (no ícone do app ou dentro dele): abre os **ajustes daquele app**. Aparece uma barrinha "segure: ajustes" enchendo. Nos ajustes: clique desce / muda o valor, segurar entra / confirma (fica salvo), "Voltar" + segurar sai.
- Apps: **Claude**, os apps opcionais instalados no PC (ex.: **CS2**, **Musica**) e **Configuracoes**.

### App CS2 (opcional)

- Tela normal: placar CT x T em cima; vida, colete, dinheiro e kills do round. "COMPRA" no tempo de compra, "VALENDO!" quando o round começa, tela branca quando você toma flash.
- **Bomba plantada**: aparece por cima de qualquer app (igual aos alertas) com os segundos grandes, barra, bip acelerando e LED vermelho piscando. Abaixo de 10 s: "SEM KIT NAO DA"; abaixo de 5 s: "JA ERA". Desarmada: tela e LED verdes. Explodiu: a tela pisca.
- **Clique** cala o bip da bomba neste round; **segurar** volta pro menu.
- Sem dados do jogo: "ABRA O CS2".

### App Musica (opcional)

- Mostra o que está tocando no PC: o **Spotify** primeiro; sem ele, o que estiver tocando (navegador, VLC...). Nome da música na faixa de cima (anda pro lado se não cabe), artista, barra de progresso e tocando/pausado.
- **1 clique** toca/pausa, **2 cliques** pulam pra próxima, **3 cliques** voltam pra anterior. Aparece um sinalzinho do comando na hora, e a tela se acerta quando o PC confirma.
- **Segurar** volta pro menu. Com música tocando a tela não dorme.
- Sem música: "ABRA O SPOTIFY".

### App Teams (opcional)

- Seu status do Teams (Disponível, Ocupado, Em reunião, Não incomodar, Ausente) e, com o app aberto, o LED na cor dele.
- Quantos chats têm mensagem nova e a próxima reunião com quanto falta. **5 min antes**: bipe, LED roxo piscando e pontinho no ícone, mesmo fora do app.
- **Clique** muta/desmuta o microfone do PC (no Linux, o microfone padrão do sistema; o botão de mudo do Teams na tela não muda junto). Numa reunião com o mudo ligado o LED fica vermelho. **Segurar** volta pro menu.
- Precisa de um app seu no portal do Azure (Entra ID) com a conta de trabalho: a janela Apps → Teams → Configurar… explica. No primeiro uso o aparelho mostra um código pra digitar em `microsoft.com/devicelogin`. Se aparecer "PECA AO TI", sua empresa exige que o administrador aprove o app.
- Só funciona com conta de trabalho/escola: a Microsoft não dá status nem chats de conta pessoal pela API.

### Musiquinhas (Configurações → Extras)

- O MiniClaude toca melodias no buzzer e **dança no ritmo**, com notinhas subindo e o LED trocando de cor a cada tempo.
- Músicas: Jingle Bells, Noite Feliz e Deck the Halls (Natal), Parabéns pra você, Brilha Estrelinha, Ode à Alegria, Para Elisa e o Tema do MiniClaude. Todas de domínio público, menos o tema, que é original.
- Na lista: **clique** passa pra próxima (a última é "Voltar"), **segurar** toca. Tocando: **clique** para, **segurar** para e volta pras Extras.
- Com o som mudo (ou Volume desligado) ele só dança.

### App Clima (opcional)

- Tempo agora (ícone animado e temperatura), máxima/mínima, chance de chuva, sensação térmica e as próximas horas.
- Com o app instalado, a temperatura também aparece no canto da tela de descanso.
- A cidade é descoberta pelo IP (ipinfo.io, com ipwho.is de reserva) e o tempo vem do Open-Meteo, grátis e sem cadastro, atualizado a cada 10 min.
- **Segurar** volta pro menu.

### App Casa (opcional, Home Assistant)

- Luzes, tomadas, ventiladores, cenas, scripts e sensores de temperatura/umidade do seu Home Assistant, numa lista.
- **Clique** passa pro próximo; **segurar** liga/desliga ou roda a cena. O último item é "Voltar".
- **Luz do Claude** (opcional): uma luz fica azul com o Claude trabalhando, verde quando termina e laranja quando espera você.
- Configure em Apps… → Casa → Configurar…: endereço do HA e um token de acesso de longa duração (perfil → Segurança). Dá pra escolher quais aparelhos aparecem; em branco, ele escolhe sozinho.

### App Claude

- Telas USO → SESSOES → AGORA → RITMO. **Clique** troca de tela; **segurar** volta pro menu.
- Sem o programa do PC respondendo, mostra "SEM CONEXAO" e como resolver.

#### Música (Spotify)

Usa os **controles de mídia do próprio Windows** (os mesmos das teclas de mídia do teclado): não precisa de login, senha nem chave do Spotify. Só lê título, artista, posição e tocando/pausado, e manda tocar/pausar, próxima e anterior.

## Aprovar pelo botão

Quando o Claude Code pede permissão (rodar um comando, editar um arquivo...), o aparelho mostra **PODE?** por cima de tudo, com a ferramenta, um resumo do pedido e uma barra de tempo, e o LED pisca laranja.

- **1 clique**: aprova. **Segurar**: recusa. **2 cliques**: decide no PC (o terminal pergunta como sempre).
- Sem resposta em 25 s, ou sem o aparelho conectado, o Claude pergunta no terminal normalmente.

## Alertas do Claude (só dentro do app Claude)

- "PRONTO!" e "ESPERANDO VOCE" aparecem **só no app Claude**: em outro app (no CS2, por exemplo) nada aparece por cima e nada bipa.
- Fora do app Claude: o LED avisa (verde piscando / laranja) e o ícone do Claude no menu ganha um pontinho. Dá pra desligar o LED nos ajustes do Claude ("Fora do app: Nada").
- No app Claude, **clique** confirma o alerta (tira da frente); **segurar** silencia o aparelho por 1 hora (segurar de novo num alerta volta o som).

## Ajustes de cada app (segurar 3 s)

| App | Ajuste | Valores (padrão em negrito) |
|---|---|---|
| Claude | Descanso | 1 min / **5 min** / 15 min / Nunca |
| Claude | Pronto some | **Nunca** / 1 min / 5 min |
| Claude | Fora do app | **So LED** / Nada |
| CS2 | Descanso | 1 min / 5 min / 15 min / **Nunca** (fica sempre ligado) |
| CS2 | Bip da bomba | Desligado / **Ligado** |
| Musica | Descanso | 1 min / **5 min** / 15 min / Nunca |
| Musica | Tocando | **Tela acesa** / Descansa |

O descanso que vale é o do app que está na tela (aberto ou na frente do menu); as Configurações usam o do Claude. Quem já tinha mudado Descanso ou Pronto some nas Configurações continua com o mesmo valor no Claude.

### Configurações gerais (app "Configuracoes")

- Abrir o app já mostra a lista de opções.
- No menu, **clique** desce pra próxima opção; **segurar** entra na opção.
- Dentro da opção, **clique** muda o valor; **segurar** confirma (fica salvo mesmo desligando) e volta pra lista.
- **Voltar** (último item) + segurar: volta pro menu de apps. Sem mexer por 1 minuto, ele fecha sozinho sem salvar.
- Opções:
  - **Volume** (Ligado/Desligado): desligado, o aparelho não faz som nenhum.
  - **Brilho** (Baixo/Medio/Alto) da tela.
  - **Luz** (Ligada/Desligada): o LED colorido.
  - **Conta**: mostra a conta do Claude que o aparelho está usando. Dentro dela, cada clique passa pra próxima conta e segurar troca (igual ao "Trocar conta" da bandeja).
- **Extras → Jogo do pulo**: o bonequinho corre e pula bugs e blocos de erro. Clique pula (e recomeça depois de perder), segurar sai. O recorde fica salvo.

## Apps (plugins)

Os apps opcionais já vêm dentro do MiniClaude; a pessoa escolhe quais instalar:

- **No instalador**: página "Apps opcionais", com uma caixinha para cada app.
- **Depois**: ícone da bandeja → **Apps…** abre a janela com Instalar / Remover.
- Pelo terminal: `python -m miniclaude plugin list | install cs2 | uninstall cs2`.

O aparelho só mostra no menu os apps instalados.

### CS2 (Counter-Strike 2)

Usa a **Game State Integration**, recurso oficial da Valve (o mesmo que programas como o da Logitech usam): o jogo manda o estado dele por HTTP só para este PC (`127.0.0.1:47778`). Não lê a memória do jogo nem mostra nada que você não veria. Jogando, o CS2 só manda os **seus** dados; o tempo da bomba é contado a partir do momento em que ela é plantada (40 s).

- **Instalar** acha a pasta do jogo pela Steam e grava `game\csgo\cfg\gamestate_integration_miniclaude.cfg` sozinho (se não achar, a janela deixa escolher a pasta). Se o CS2 estiver aberto, feche e abra de novo.
- **Remover** (ou desinstalar o MiniClaude) apaga só esse arquivo; os de outros programas ficam.
- Se o CS2 for instalado depois, ou um update apagar o arquivo, o MiniClaude coloca de novo sozinho.

## Alertas

- **Pronto**: LED verde piscando, nome da sessão em cima, bonequinho pulando e PRONTO! grande. Sem som. Some sozinho quando você manda outra mensagem naquela sessão.
- **Esperando você** (pedido de permissão): LED laranja, tela piscando, sem som. Some quando a sessão volta a trabalhar.

## Limite do plano (5h / semanal)

- **LED** (quando não tem alerta): mostra o maior uso entre o limite de 5h e o semanal. **Azul** até 74%, **amarelo** de 75% a 89%, **vermelho** de 90% pra cima. Fica fraquinho parado e "respira" enquanto o Claude trabalha. Verde é só pro PRONTO.
- **Bip de renovou**: três notinhas subindo quando o limite de 5h (ou o semanal) renova. Respeita o Volume.

Vem de um endpoint **não documentado** da Anthropic e usa o login do Claude Code de terminal em `~/.claude/.credentials.json` (o app desktop guarda o dele em outro lugar). O MiniClaude renova esse login sozinho antes de vencer e grava o novo no mesmo arquivo. Sem login, a tela mostra `--%` e o resto funciona normal.

### Duas contas (Trocar conta)

No ícone da bandeja: **Trocar conta ▸ Conta 1 — e-mail / Conta 2 — e-mail / Adicionar outra conta…**. A conta marcada é a que o aparelho mostra (limite de 5h, semanal e Ritmo); a troca vale na hora, sem reiniciar.

- **Conta 1** é o login normal do Claude Code (`~/.claude`).
- **Adicionar outra conta…** cria `%APPDATA%\MiniClaude\contas\2` e abre `claude auth login` só para ela (com `CLAUDE_CONFIG_DIR`, o jeito que a documentação do Claude Code indica para várias contas). Entre no navegador com a outra conta; o e-mail aparece no menu quando o login termina.
- Trocar de conta **não muda o Claude Code do terminal**: ele continua na conta em que estiver. Os "tokens hoje" continuam somando todas as sessões do PC.
- Para tirar uma conta extra, feche o MiniClaude e apague a pasta dela em `%APPDATA%\MiniClaude\contas`.

## Desenvolvimento

```powershell
pip install -e "pc[dev]"
python -m pytest pc
cd firmware; pio test -e native
```
