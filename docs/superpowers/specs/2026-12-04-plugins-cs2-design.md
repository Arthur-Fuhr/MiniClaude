# Plugins do MiniClaude e app CS2

## Por quê

O MiniClaude vai ter vários "aplicativos", um por integração, no menu tipo celular do
aparelho. Cada pessoa escolhe quais quer. Alguns precisam mexer em outro programa: o do CS2 só
funciona se um arquivo for colocado dentro da pasta do jogo. O objetivo é que isso seja **um
clique**: a pessoa marca o plugin (no instalador ou depois, pela bandeja) e o MiniClaude faz o
resto sozinho.

O primeiro plugin é o **CS2**: cronômetro da bomba, vida, dinheiro, kills etc., usando a Game
State Integration (GSI) oficial da Valve (pesquisa: notas `pesquisa-cs2-gsi.md` da sessão).

## Metas

- Plugins **já vêm dentro** do MiniClaude (decidido pelo usuário). "Instalar" = ligar e
  preparar o que for preciso (no CS2: gravar o `.cfg` no jogo). "Remover" = desligar e apagar
  o que foi colocado.
- Tela **Apps** no PC (janela, tipo a de plugins do Claude): um cartão por plugin com nome,
  descrição, situação e botão Instalar/Remover.
- No **instalador**: página com caixinhas dos plugins opcionais.
- No **aparelho**: só aparece no menu o app que está instalado no PC.
- App CS2 no aparelho, com o cronômetro da bomba como destaque.

## Não-metas

- Loja pela internet, baixar plugin, plugin de terceiros.
- Qualquer coisa além da GSI oficial no CS2 (nada de ler memória do jogo, radar, wallhack).
- Dados de outros jogadores (só vêm como espectador; o app mostra só o próprio jogador).

## Anti-metas

- Mexer em arquivo do jogo sem a pessoa ter escolhido o plugin.
- Apagar/alterar arquivo de GSI de outros programas (ex.: `gamestate_integration_logitech.cfg`).
- Cronômetro da bomba travar ou pular se a USB atrasar.

## Abordagens

1. **Plugins embutidos, liga/desliga** (escolhida pelo usuário): todo código vem no
   instalador; a tela só liga, desliga e configura. Simples, offline, seguro.
2. Loja pela internet: mais flexível, mas muito mais trabalho e risco; o firmware precisaria
   ser regravado do mesmo jeito. Descartada.

## Desenho

### PC (`pc/miniclaude`)

- `plugins/__init__.py`: lista de plugins e interface comum:
  `id`, `name`, `description`, `optional` (Claude não é), `status(cfg) -> (ok, texto)`,
  `install(cfg)`, `uninstall(cfg)`, `start(daemon, cfg)` / `stop()`.
  - `claude`: sempre instalado (é o que existe hoje).
  - `cs2`: o novo.
- `config.toml` ganha `plugins = ["cs2"]` (os opcionais instalados) e `cs2_token`.
- `plugins/cs2_paths.py`: acha a pasta `cfg` do CS2: Steam pelo registro
  (`HKCU\Software\Valve\Steam\SteamPath`), bibliotecas em
  `steamapps/libraryfolders.vdf` (a que tem o app `730`), depois
  `steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg`. Se não achar, a janela
  oferece "Escolher pasta do CS2…".
- `plugins/cs2.py`:
  - Instalar: grava `gamestate_integration_miniclaude.cfg` com `uri http://127.0.0.1:47778`,
    `buffer 0.1`, `throttle 0.1`, `heartbeat 5`, um token aleatório em `auth`, e os blocos
    `provider, map, round, player_id, player_state, player_match_stats` (+ `map_round_wins`).
    Remover: apaga só esse arquivo.
  - Servidor HTTP local (só `127.0.0.1`, porta 47778, thread) recebe o JSON, confere o token
    e ignora dados de outro jogador (`player.steamid != provider.steamid`, ex.: morto
    assistindo).
  - Monta o estado e manda pro aparelho `{"t":"cs2",...}` quando muda e a cada 5 s enquanto o
    jogo manda dados: fase do round, vida, colete, capacete, dinheiro, kills/HS do round,
    flash, fogo, placar CT x T, time, mapa.
  - Bomba: guarda a hora em que `round.bomb` virou `planted` e manda `"bomb":"p","left":ms`
    (40 s menos o que já passou). O aparelho conta sozinho a partir daí. `defused`/`exploded`
    viram `"d"`/`"e"`.
- `apps_msg(["cs2"])` = `{"t":"apps","on":["cs2"]}`: no heartbeat e ao reconectar, diz ao
  aparelho quais apps mostrar.
- `plugins_window.py` (tkinter, igual à janela Conectar): cartões com Instalar/Remover, linha
  de situação ("Instalado no CS2 ✓ — se o jogo estiver aberto, feche e abra de novo",
  "CS2 não encontrado neste PC") e "Abrir pasta". Aberta pela bandeja: item **Apps…**.
- CLI: `miniclaude plugin list | install <id> | uninstall <id>` (o instalador usa).
- `uninstall` (desinstalar o MiniClaude) também remove os plugins (apaga o `.cfg` do CS2).

### Instalador (`packaging/installer.iss`)

- Página `[Tasks]` "Apps opcionais" com a caixinha **App CS2 (Counter-Strike 2)**, desmarcada
  por padrão. Marcada → `MiniClaude.exe plugin install cs2`.
- Reinstalar não desliga o que já estava instalado.

### Aparelho (`firmware`)

- `DeviceState` ganha `apps_on` (quais apps opcionais mostrar) e um bloco `cs2` com os campos
  acima + `bomb_end_ms` (millis local) + `last_cs2_ms`.
- Menu mostra Claude, os apps instalados (CS2) e Configurações. Se o app aberto for
  desinstalado, volta pro menu.
- App **CS2** (ícone: bombinha C4 com LED piscando):
  - Tela normal: faixa amarela com placar `CT 5 x 3 T`; parte azul com vida grande, colete
    (+ capacete), `$ dinheiro` e kills do round (bolinhas; cheia = headshot).
  - Compra (freezetime): "COMPRA". Começou o round: "VALENDO!" por ~1,5 s.
  - Flash: tela branca enquanto estiver bem cegado (e piscando no fim).
  - Sem dados do jogo há > 15 s: "Abra o CS2" com dica.
  - Clique: silencia os bips da bomba neste round. Segurar: volta pro menu.
- **Bomba plantada** (tela cheia, por cima do menu e de qualquer app que não esteja
  ocupado, como os alertas; só se o app CS2 estiver instalado): número grande dos segundos
  (com décimo abaixo de 10 s), barra que esvazia, "SEM KIT NAO DA" abaixo de 10 s e "JA ERA"
  abaixo de 5 s. Bip acelerando (1 por segundo → bem rápido no fim), LED vermelho piscando
  no mesmo ritmo. Desarmada: "DESARMADA", LED verde, bip feliz, 3 s. Explodiu: tela pisca
  invertida, 2 s. Respeita Volume e Luz das Configurações e o silenciar.
- Lógica pura (cronômetro, ritmo dos bips, quais apps aparecem) em `lib/core` com testes
  nativos.

## Decisões minhas (o usuário pode mudar)

- Porta 47778 (a 47777 já é dos ganchos; a 5000 é da Logitech).
- Caixinha do CS2 desmarcada por padrão no instalador.
- Bomba aparece por cima de tudo (menos menu de configurações/jogo), não só dentro do app.
- Só dados do próprio jogador.

## Para quem for construir

- Nomes exatos dos campos do JSON: conferir com uma partida real ou o exemplo do
  CounterStrike2GSI; testes com payloads de exemplo.
- Desenho exato das telas dentro de 128x64 fica a critério, seguindo o estilo das telas
  atuais.
