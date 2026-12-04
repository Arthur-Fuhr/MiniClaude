# MiniClaude — design

Data: 2026-12-04

## Intenção

Um aparelhinho de mesa (ESP32 + OLED 0,96" + 1 botão, depois numa caixinha impressa em 3D) que mostra o uso do **Claude Code** e avisa, apitando e piscando, quando o Claude terminou uma tarefa ou está esperando o usuário. Assim ele pode fazer outra coisa enquanto o Claude trabalha, sem ficar olhando o app. Também mostra quanto do limite do plano já foi gasto, pra saber se vai bater no limite.

O usuário usa o Claude Code pelo **app desktop** (não pelo terminal). O app usa o mesmo Claude Code por baixo: as sessões ficam em `~/.claude/projects/<projeto>/<sessão>.jsonl` e os ganchos de `~/.claude/settings.json` valem pra ele (verificado na máquina do usuário).

## Objetivos

- Alerta de "pronto": quando o Claude termina, o aparelho apita e a tela pisca até o usuário apertar o botão.
- Alerta de "esperando você" (pedido de permissão): igual, mas com outro padrão de apito.
- Tela de uso: % do limite de 5h, % semanal, tokens gastos hoje e tempo até o reset de 5h.
- Telas extras, trocadas a cada clique.
- Funcionar no Windows primeiro; o código do PC precisa ser portável pro Linux.

## Fora do escopo (por enquanto)

- Chat do claude.ai e outros produtos. Só Claude Code.
- Wi‑Fi / Bluetooth.
- Modelo 3D da caixinha (fase seguinte).
- Funcionar sem instalar nada no PC. O ESP32 do kit não consegue se passar por pendrive, e o Windows não deixa programas abrirem sozinhos a partir de um USB. O usuário aceitou instalar uma vez.
- Aprovar permissões do Claude pelo botão do aparelho.

## Anti-objetivos

- Atrapalhar o Claude Code: os ganchos não podem travar nem atrasar o Claude se o aparelho estiver desligado ou se o programinha não estiver rodando. Gancho falhou → sai silencioso e rápido.
- Apito que não para ou que dispara à toa (por exemplo em cada sub-agente).
- Tela poluída: no máximo ~4 linhas de conteúdo por tela.

## Hardware

Tudo vem do kit que o usuário já tem:
- "Módulo de placa de desenvolvimento ESP32", provavelmente um ESP32-WROOM DevKit com micro-USB e chip USB-serial CP2102 ou CH340.
- Módulo OLED SSD1306 0,96" 128×64 I²C, **separado da placa**, ligado por jumpers na protoboard. Provavelmente de **duas cores**: linhas 0–15 amarelas e 16–63 azuis, fixas pelo hardware. O layout usa isso: a faixa de cima é a barra de status. O mesmo layout funciona num OLED de uma cor só.
- 1 botão (tecla de interruptor), com pull-up interno, ativo em LOW e debounce no software.
- **Buzzer passivo** ("campainha passiva"), tocado por PWM (`ledc`), com tons diferentes pra cada alerta.
- **LED RGB** com resistores de 220 Ω: verde = pronto, laranja = esperando você, apagado = sem alerta. Opcional: azul fraco "respirando" enquanto o Claude trabalha. Foi proposto por mim e o usuário não recusou.
- Ligado no PC por USB: o mesmo cabo leva energia e dados (serial).

Pinos padrão em `config.h` (decisão minha; evitei os pinos de boot):

| Peça | GPIO |
|---|---|
| OLED SDA / SCL | 21 / 22 |
| Botão (outro lado no GND) | 4 |
| Buzzer passivo | 25 |
| LED RGB R / G / B | 26 / 27 / 14 |

Em `config.h` também fica um flag pro LED RGB ser de catodo comum ou anodo comum, porque não sabemos qual é o do kit. O plano inclui um esquema de ligação.

## Abordagens consideradas

1. **USB serial + programinha em Python** — **escolhida pelo usuário.** O cabo de energia também leva os dados, não precisa configurar rede e o Python roda no Windows e no Linux.
2. Wi‑Fi (o PC manda os dados pro ESP32 pela rede): o cubinho pode ficar longe do PC, mas precisa configurar a rede e ainda precisa de cabo de energia. Descartada.
3. Programa compilado (Go, `.exe` único): mais fácil de distribuir, mas mais lento de ajustar enquanto a gente testa. Fica pra depois.

## Arquitetura

```
Claude Code (app)                PC                                ESP32
 ├─ ganchos (settings.json) ──► hook.py ──(HTTP localhost)──► daemon.py ──(USB serial)──► firmware ─► OLED/buzzer
 ├─ ~/.claude/projects/*.jsonl ─────────────────────────────► daemon.py           ◄── botão (ACK)
 └─ endpoint de uso da Anthropic (não documentado) ─────────► daemon.py
```

### 1. Firmware (`firmware/`, PlatformIO, Arduino-ESP32, U8g2)

- Recebe mensagens JSON, uma por linha, pela serial (115200), e guarda o estado mais recente de cada tipo.
- Desenha a tela atual: barra de status no amarelo, conteúdo no azul.
- **Botão:**
  - clique curto com alerta ativo → confirma o alerta (para apito e pisca) e manda `{"t":"ack"}` pro PC;
  - clique curto sem alerta → próxima tela;
  - segurar ~1,5 s → silencia o buzzer por 1 h (ou desfaz o silêncio). Com o buzzer silenciado, a tela ainda pisca.
- **Alerta:** desenhado por cima de qualquer tela. A tela pisca (inverte) e o buzzer apita num padrão que se repete (ex.: bip-bip a cada 2 s) até o ACK.
  - "pronto": bip-bip agudo;
  - "esperando você": bip longo grave.
  - Se chegarem vários alertas, eles entram numa fila curta. O ACK confirma o que está na tela e mostra o próximo.
- **Sem dados do PC há mais de 15 s:** mostra "PC desconectado" na barra de status.
- Protege a tela contra marcas: depois de 10 min sem mudanças, desliza o conteúdo uns poucos pixels ou diminui o brilho (decisão de quem constrói).

### 2. Daemon (`pc/daemon.py`, Python 3.11 + pyserial)

- Encontra a porta do ESP32 sozinho, procurando o VID/PID dos chips USB-serial comuns (CP210x, CH340). A porta pode ser fixada em `config.toml`. Se o cabo sair, tenta reconectar sozinho.
- Abre um servidor HTTP em `127.0.0.1:47777` pra receber os eventos dos ganchos.
- **Tokens:** lê de forma incremental os `.jsonl` de `~/.claude/projects/` e soma `usage` (input, output, cache creation, cache read) por dia, no fuso local. "Tokens de hoje" = input + output + cache creation (cache read aparece separado ou fica de fora, pra não inflar o número; decisão de quem constrói, documentada). A mesma leitura alimenta o histórico de 7 dias e a lista de sessões recentes (projeto = nome da pasta `cwd`; horário da última mensagem).
- **Experiência "plug and play" (decidida pelo usuário):**
  - Instala uma vez. Depois o programa fica na bandeja do Windows e inicia junto com o Windows.
  - Fica de olho nas portas USB (`serial.tools.list_ports` a cada ~2 s). Quando o MiniClaude é plugado, ele se conecta sozinho.
  - Na **primeira vez**, abre uma janelinha: "MiniClaude conectado. Conectar à sua conta do Claude?" com o botão **Conectar**. Clicar ali é o consentimento do usuário pra ler o login que o Claude Code já guarda no PC. Sem senha, e a chave vai só pra Anthropic.
  - A resposta fica salva no `config.toml`. Depois disso, plugou funcionou.
  - Se o usuário recusar, ou se não achar o login, mostra só os tokens e `--%` no limite.
  - O ícone da bandeja tem menu: status, reconectar, desconectar a conta, sair.
  - Decisão minha: `pystray` + `tkinter`, empacotado com PyInstaller e instalador Inno Setup.
- **Limites do plano** (só depois do consentimento): a cada 60 s consulta o endpoint de uso OAuth da Anthropic, o mesmo que a tela de Uso do Claude usa: utilização de 5h e de 7 dias, com o horário de reset. É **não documentado**. Quem constrói precisa confirmar o endpoint, os headers e onde fica o token OAuth no Windows com o app desktop. Pode estar em `~/.claude/.credentials.json`, mas esse arquivo tem só 221 bytes na máquina do usuário e talvez não tenha o token. Não ler nem mostrar o conteúdo dos arquivos de credencial em logs. Se falhar, manda `null` e a tela mostra `--%`. O resto continua funcionando.
- Manda os estados pro ESP32 quando mudam, e no máximo a cada 5 s manda um heartbeat.
- Fase 1: roda pelo terminal (`python -m miniclaude`), e o script `pc/install_hooks.py` instala os ganchos. Fase 2: o instalador cuida de tudo, inclusive iniciar com o Windows.

### 3. Ganchos (`pc/hook.py` + trecho no `~/.claude/settings.json`)

- Eventos usados:
  - `UserPromptSubmit` → sessão "trabalhando";
  - `PreToolUse` → atividade atual (nome da ferramenta e arquivo/comando, curto);
  - `Stop` → "pronto";
  - `Notification` → "esperando você" (pedido de permissão);
  - `SessionStart` / `SessionEnd`.
- `SubagentStop` **não** dispara alerta.
- `hook.py` lê o JSON do stdin, faz um POST pro daemon com timeout de 300 ms e **sempre sai com código 0**, mesmo com o daemon fora do ar.
- O instalador **adiciona** os ganchos ao `settings.json` existente, sem apagar o que já está lá, e faz um backup antes.
- Ignora `Stop` de turnos muito curtos? Não, todo `Stop` alerta (o usuário quer saber sempre que fica pronto). Quem constrói pode adicionar opção pra ignorar.

### Protocolo serial (JSON por linha)

PC → ESP32:
- `{"t":"usage","h5":78,"wk":31,"tok":1234567,"rst":6120}` (porcentagens podem vir `null`; `rst` em segundos)
- `{"t":"now","proj":"MiniClaude","act":"Edit main.cpp","since":180,"state":"working|idle|waiting"}`
- `{"t":"sessions","items":[{"p":"MiniClaude","s":"done","ago":120},...]}` (até 4)
- `{"t":"hist","days":[...7 inteiros de tokens...]}`
- `{"t":"alert","kind":"done|waiting","proj":"MiniClaude"}`
- `{"t":"clear"}` (o alerta foi resolvido pelo PC, por exemplo quando o usuário voltou ao app e mandou outra mensagem)
- `{"t":"time","epoch":...,"tz":-10800}` (pro relógio)

ESP32 → PC: `{"t":"ack"}`, `{"t":"hello","fw":"0.1"}`

## Telas (ordem do clique)

Barra de status amarela (16 px): nome da tela à esquerda, hora à direita; sininho riscado quando silenciado; "PC?" quando desconectado.

1. **Uso**
   ```
   USO              14:32
   5h  ████████░░  78%
   Sem ███░░░░░░░  31%
   Hoje 1,2M  rst 1h42
   ```
2. **Agora**: projeto, o que o Claude está fazendo e há quanto tempo; "parado" quando ocioso.
3. **Sessões**: até 4 linhas com `projeto  status  há quanto tempo`.
4. **Histórico**: 7 barrinhas com os tokens por dia e o dia de hoje destacado.
5. **Mascote**: bichinho animado. Acordado e agitado quando trabalhando, dormindo (Zzz) quando parado, olhando pra cima quando esperando.

Alerta (por cima de tudo):
```
PRONTO!          14:32
   MiniClaude
 aperte o botão
```
"Esperando você" segue o mesmo formato, com outro texto.

As telas 2–5 foram propostas por mim. O usuário não pediu cada uma, mas também não recusou nenhuma.

**Fases** (a 2 combinada com o usuário; o resto foi decisão minha):
1. Firmware com Uso + alertas + botão + buzzer + LED. Daemon rodando pelo terminal e ganchos.
2. Programa na bandeja + janelinha "Conectar" + instalador (plug and play).
3. Telas Agora + Sessões.
4. Histórico + Mascote.

Cada fase funciona sozinha.

## Estrutura do repositório

```
MiniClaude/
  firmware/  (platformio.ini, src/, include/config.h)
  pc/        (daemon.py, hook.py, claude_data.py, usage_api.py, serial_link.py, config.toml, install_windows.ps1, tests/)
  docs/
```

## Testes

- PC: testes `pytest` para o parser dos `.jsonl` (com arquivos de exemplo), a agregação por dia, o formato do protocolo e o `hook.py` saindo rápido com código 0 quando o daemon está fora do ar.
- Firmware: compila no PlatformIO. Um modo simulado (`pc/fake_sender.py`) manda estados de exemplo, pra testar as telas no aparelho sem o Claude.

## Pendências e riscos

- Endpoint de uso não documentado: pode mudar ou sumir.
- Ninguém sabe ainda se o OLED é de duas cores; vamos testar.
- Os pinos da placa ainda não estão confirmados.
- PlatformIO não está instalado no PC do usuário (Python 3.11.9 está). O plano precisa incluir a instalação.
- Linux: depois. Muda só o instalador (systemd user service) e a descoberta da porta.
