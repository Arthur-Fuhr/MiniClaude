# MiniClaude — Fase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O aparelho (ESP32 + OLED + botão + buzzer + LED RGB) mostra a tela de Uso e alerta "pronto" / "esperando você" vindos do Claude Code, com um daemon Python rodando pelo terminal no Windows.

**Architecture:** Ganchos do Claude Code chamam `python -m miniclaude.hook`, que faz POST num servidor HTTP local do daemon. O daemon também soma os tokens dos `.jsonl` locais e consulta o endpoint de uso da Anthropic (só com consentimento). Ele manda tudo pro ESP32 como JSON por linha, pela USB serial. O firmware guarda o estado, desenha no OLED e cuida do botão, do buzzer e do LED.

**Tech Stack:** Python 3.11 (pyserial, pytest; stdlib `http.server`, `urllib`, `tomllib`), PlatformIO + Arduino-ESP32, U8g2, ArduinoJson 7, Unity (testes nativos com o g++ do MSYS2, que já está instalado).

**Spec:** `docs/superpowers/specs/2026-12-04-miniclaude-design.md`

**Fora desta fase:** bandeja do Windows, janela "Conectar", instalador (Fase 2); telas Agora/Sessões (Fase 3); Histórico/Mascote (Fase 4).

## Global Constraints

- Só Claude Code. Os dados vêm de `~/.claude/projects/**/*.jsonl` e dos ganchos em `~/.claude/settings.json`.
- Python 3.11. O pacote fica em `pc/` e é instalado com `pip install -e pc[dev]`.
- O gancho **nunca** atrapalha o Claude: timeout de 300 ms no POST e sai **sempre** com código 0.
- `SubagentStop` não dispara alerta.
- Serial: 115200 baud, um JSON por linha (`\n`), UTF-8.
- Servidor HTTP: `127.0.0.1:47777`, `POST /event`.
- Tokens do dia = input + output + cache_creation (sem cache_read), por dia no fuso local.
- Endpoint de uso: consultado a cada 60 s, só depois do consentimento. Se falhar, `h5`/`wk` = `null` e a tela mostra `--%`.
- Nunca registrar em log nem imprimir conteúdo de credenciais.
- OLED SSD1306 128×64 I²C. Barra de status em y 0–15 (amarelo); conteúdo em y 16–63.
- Pinos: SDA 21, SCL 22, botão 4 (`INPUT_PULLUP`, ativo LOW), buzzer 25 (`ledc`), LED R/G/B 26/27/14 (flag `LED_COMMON_ANODE`).
- Clique curto: confirma o alerta ou troca de tela. Segurar ≥ 1500 ms: liga/desliga o silêncio de 1 h.
- Sem mensagem do PC há > 15 s → "PC?" na barra de status. Daemon manda heartbeat a cada 5 s.
- Todo texto que aparece pro usuário é em português.

## Review Focus

- Transcripts repetem a mesma resposta em várias linhas (mesmo `message.id` + `requestId`) → tokens contados **uma vez** só (teste na Task 2).
- `.jsonl` sendo escrito no meio de uma linha (última linha incompleta) → ignora a linha sem quebrar e lê ela no próximo ciclo (teste na Task 2).
- Cabo USB desconectado/reconectado com o daemon rodando → daemon não cai e reconecta sozinho (teste na Task 5).
- `settings.json` do usuário já tem outros ganchos ou não existe → instalador preserva tudo, não duplica os nossos e faz backup (teste na Task 6).
- Dois alertas seguidos de sessões diferentes, e a sessão volta a trabalhar antes do ACK → fila no firmware; `clear` remove só o alerta daquela sessão (testes nas Tasks 4 e 7).

---

### Task 1: Esqueleto do projeto e protocolo

**Files:**
- Create: `.gitignore` (`.pio/`, `__pycache__/`, `*.egg-info/`, `.venv/`, `pc/config.toml`)
- Create: `pc/pyproject.toml` (nome `miniclaude`, deps `pyserial>=3.5`; extra `dev` = `pytest`)
- Create: `pc/miniclaude/__init__.py`, `pc/miniclaude/protocol.py`
- Test: `pc/tests/test_protocol.py`

**Interfaces:**
- Produces (em `miniclaude.protocol`, todas retornam `bytes` terminados em `b"\n"`, JSON compacto `separators=(",",":")`, `ensure_ascii=False`):
  - `usage_msg(h5: int|None, wk: int|None, tok: int, rst: int|None) -> bytes` → `{"t":"usage","h5":..,"wk":..,"tok":..,"rst":..}`
  - `alert_msg(kind: Literal["done","waiting"], proj: str, sid: str) -> bytes` → `{"t":"alert","kind":..,"proj":..,"sid":..}`
  - `clear_msg(sid: str) -> bytes` → `{"t":"clear","sid":..}`
  - `now_msg(state: Literal["working","idle","waiting"]) -> bytes` → `{"t":"now","state":..}`
  - `time_msg(epoch: int, tz: int) -> bytes` → `{"t":"time","epoch":..,"tz":..}` (`tz` = offset em segundos)
  - `parse_device_line(line: bytes) -> dict|None` → dict se for JSON com `"t"`, senão `None`
  - `proj` é cortado em 16 caracteres; `sid` são os 8 primeiros caracteres do session_id

- [ ] **Step 1:** `git init` na raiz, criar `.gitignore`, `pip install -e pc[dev]` e `pip install platformio`. Esperado: `pio --version` e `python -m pytest --version` funcionam.
- [ ] **Step 2: Testes que falham**

```python
from miniclaude.protocol import usage_msg, alert_msg, clear_msg, parse_device_line
import json

def test_usage_msg_with_nulls():
    assert usage_msg(None, None, 1234567, None) == b'{"t":"usage","h5":null,"wk":null,"tok":1234567,"rst":null}\n'

def test_alert_msg_truncates_project():
    m = json.loads(alert_msg("done", "UmProjetoComNomeMuitoLongo", "abcdef12"))
    assert m == {"t": "alert", "kind": "done", "proj": "UmProjetoComNome", "sid": "abcdef12"}

def test_parse_device_line():
    assert parse_device_line(b'{"t":"ack"}\r\n') == {"t": "ack"}
    assert parse_device_line(b"garbage boot log\n") is None
    assert parse_device_line(b'{"x":1}\n') is None
```

- [ ] **Step 3:** `python -m pytest pc/tests/test_protocol.py -v` → FAIL (módulo não existe).
- [ ] **Step 4:** Implementar `protocol.py`.
- [ ] **Step 5:** Rodar de novo → PASS.
- [ ] **Step 6:** Commit `chore: project skeleton and serial protocol`.

### Task 2: Contagem de tokens dos transcripts

**Files:**
- Create: `pc/miniclaude/claude_data.py`
- Test: `pc/tests/test_claude_data.py` (cria `.jsonl` de exemplo em `tmp_path`)

**Interfaces:**
- Produces:
  - `class TokenTally: __init__(self, projects_dir: Path)`; `scan(self) -> None` (incremental: guarda offset por arquivo e só lê bytes novos de linhas completas; usa `rglob("*.jsonl")`, que também pega `subagents/`); `tokens_on(self, day: date) -> int`.
  - Linha relevante: `type == "assistant"` com `message.usage`; data = `timestamp` (ISO UTC) convertida pro fuso local; chave de dedupe = `(message.id, requestId)`.

- [ ] **Step 1: Testes que falham**

```python
def test_counts_input_output_cache_creation_not_cache_read(tmp_path): ...
    # 1 linha usage {input:10, output:5, cache_creation_input_tokens:100, cache_read_input_tokens:9999}
    assert tally.tokens_on(day) == 115

def test_duplicate_message_and_request_counted_once(tmp_path): ...
    # mesma linha 3x com o mesmo message.id e requestId → 115

def test_partial_last_line_read_on_next_scan(tmp_path): ...
    # escreve linha sem "\n" → scan → 0; completa a linha → scan → 115

def test_day_uses_local_timezone(tmp_path, monkeypatch): ...
    # monkeypatch TZ="America/Sao_Paulo" (time.tzset não existe no Windows: passar tz explícito via
    # TokenTally(projects_dir, tz=ZoneInfo("America/Sao_Paulo"))); timestamp "2026-12-05T01:30:00Z" conta em 2026-12-04

def test_ignores_non_assistant_and_malformed_lines(tmp_path): ...
```

Assinatura final: `TokenTally(projects_dir: Path, tz: tzinfo | None = None)` (`None` = fuso local da máquina). Adicionar `tzdata` nas deps de dev (o Windows não traz a base de fusos).

- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar. Abrir os arquivos em modo binário, `seek(offset)`, processar até o último `\n` e avançar o offset só até ali.
- [ ] **Step 4:** Rodar → PASS. Também rodar uma vez contra o `~/.claude/projects` real e conferir se o número é plausível: `python -c "from miniclaude.claude_data import TokenTally; ..."`.
- [ ] **Step 5:** Commit `feat: token tally from Claude Code transcripts`.

### Task 3: Limites do plano (endpoint não documentado)

**Files:**
- Create: `pc/miniclaude/usage_api.py`
- Test: `pc/tests/test_usage_api.py`

**Interfaces:**
- Produces:
  - `@dataclass Limits: h5: int|None; wk: int|None; reset_5h_s: int|None`
  - `read_oauth_token(claude_dir: Path) -> str|None`: lê `claude_dir/".credentials.json"`, chave `claudeAiOauth.accessToken`; retorna `None` se o arquivo ou a chave não existir.
  - `parse_usage(payload: dict, now: datetime) -> Limits`: `five_hour.utilization` e `seven_day.utilization` arredondados pra `int`; `reset_5h_s` = `five_hour.resets_at - now` em segundos (mínimo 0).
  - `fetch_limits(token: str, timeout: float = 5.0) -> Limits|None`: `GET https://api.anthropic.com/api/oauth/usage` com headers `Authorization: Bearer <token>`, `anthropic-beta: oauth-2025-04-20`. Qualquer erro → `None`.

- [ ] **Step 0 (investigar, sem expor segredos):** confirmar onde fica o token. Rodar `python -c "import json,pathlib;d=json.load(open(pathlib.Path.home()/'.claude/.credentials.json'));print({k:list(v) if isinstance(v,dict) else type(v).__name__ for k,v in d.items()})"`. Isso imprime **só os nomes das chaves**. Se `claudeAiOauth.accessToken` não existir (o app desktop pode guardar o login em outro lugar), parar e reportar o que foi encontrado. O resto da fase continua com `Limits(None, None, None)`. Testar `fetch_limits` uma vez manualmente e imprimir só o status HTTP e as chaves da resposta. Se o formato for diferente, ajustar `parse_usage` e os testes ao formato real.
- [ ] **Step 1: Testes que falham**

```python
def test_parse_usage():
    now = datetime(2026,12,4,12,0,tzinfo=timezone.utc)
    p = {"five_hour":{"utilization":78.4,"resets_at":"2026-12-04T13:42:00Z"},
         "seven_day":{"utilization":31.0,"resets_at":"2026-12-08T00:00:00Z"}}
    assert parse_usage(p, now) == Limits(h5=78, wk=31, reset_5h_s=6120)

def test_parse_usage_missing_fields():
    assert parse_usage({}, now) == Limits(None, None, None)

def test_read_oauth_token_missing_file(tmp_path):
    assert read_oauth_token(tmp_path) is None

def test_fetch_limits_returns_none_on_http_error(monkeypatch): ...  # urlopen levanta HTTPError → None
```

- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Commit `feat: plan limits from usage endpoint`.

### Task 4: Estado dos alertas a partir dos ganchos

**Files:**
- Create: `pc/miniclaude/alerts.py`
- Test: `pc/tests/test_alerts.py`

**Interfaces:**
- Consumes: `alert_msg`, `clear_msg`, `now_msg` (Task 1).
- Produces: `handle_hook_event(event: dict) -> list[bytes]`. Função pura que recebe o JSON que o Claude Code manda pro gancho (`hook_event_name`, `session_id`, `cwd`, …). Projeto = `Path(cwd).name`.
  - `UserPromptSubmit` → `[clear_msg(sid), now_msg("working")]`
  - `Stop` → `[alert_msg("done", proj, sid), now_msg("idle")]`
  - `Notification` com `notification_type == "idle_prompt"` → `[]` (o `Stop` já alertou); qualquer outro `Notification` → `[alert_msg("waiting", proj, sid), now_msg("waiting")]`
  - `SubagentStop` e qualquer outro evento → `[]`

- [ ] **Step 1:** Testes que falham, um por linha acima, mais: evento sem `cwd` → proj `"?"`; evento sem `session_id` → `[]`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: map Claude Code hook events to device messages`.

### Task 5: Link serial e daemon

**Files:**
- Create: `pc/miniclaude/serial_link.py`, `pc/miniclaude/hook_server.py`, `pc/miniclaude/daemon.py`, `pc/miniclaude/__main__.py`, `pc/miniclaude/config.py`
- Test: `pc/tests/test_serial_link.py`, `pc/tests/test_hook_server.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces:
  - `find_port(ports=None) -> str|None`: escolhe a primeira porta com VID `0x10C4` (CP210x) ou `0x1A86` (CH340); `ports` injetável pra teste (padrão `serial.tools.list_ports.comports()`).
  - `class SerialLink: __init__(self, port_finder=find_port, opener=serial.Serial)`; `send(self, data: bytes) -> bool` (se não estiver conectado tenta conectar; erro de escrita → fecha e retorna `False`, sem levantar exceção); `read_lines(self) -> list[bytes]`.
  - `start_hook_server(on_event: Callable[[dict], None], port: int = 47777) -> ThreadingHTTPServer`: `POST /event` com corpo JSON → chama `on_event` e responde 204; corpo inválido → 400.
  - `config.py`: `load_config(path) -> dict` / `save_config(path, cfg)`, arquivo `pc/config.toml` com `port = ""` e `account_connected = false`. Escreve TOML simples à mão (sem dependência nova).
  - `python -m miniclaude [--connect-account]`: `--connect-account` pergunta no terminal "Conectar à sua conta do Claude para ver o limite do plano? [s/N]" e salva a resposta. Loop principal: a cada 5 s `tally.scan()` + `usage_msg` + `time_msg`; a cada 60 s `fetch_limits` (se `account_connected`); eventos dos ganchos → `handle_hook_event` → `send`; ao reconectar manda o estado atual de novo; linhas do device são logadas (`ack`, `hello`).

- [ ] **Step 1: Testes que falham**

```python
def test_find_port_prefers_known_vids():
    ports = [FakePort("COM3", vid=0x8087), FakePort("COM7", vid=0x10C4)]
    assert find_port(ports) == "COM7"

def test_send_survives_unplug():
    # opener retorna um fake cujo write levanta SerialException na 2ª chamada
    link = SerialLink(port_finder=lambda: "COM7", opener=fake_opener)
    assert link.send(b"a\n") is True
    assert link.send(b"b\n") is False      # desplugou, não levanta exceção
    assert link.send(b"c\n") is True       # reconectou (opener chamado 2x)

def test_hook_server_calls_callback():
    got = []; srv = start_hook_server(got.append, port=0)  # porta livre
    # POST {"hook_event_name":"Stop"} → 204 e got == [{"hook_event_name":"Stop"}]
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS (`python -m pytest pc -v`, tudo verde).
- [ ] **Step 5:** Commit `feat: serial link, hook server and daemon loop`.

### Task 6: Gancho e instalador dos ganchos

**Files:**
- Create: `pc/miniclaude/hook.py`, `pc/miniclaude/install_hooks.py`
- Test: `pc/tests/test_hook.py`, `pc/tests/test_install_hooks.py`

**Interfaces:**
- Produces:
  - `python -m miniclaude.hook`: lê o stdin inteiro, faz POST em `http://127.0.0.1:47777/event` com `timeout=0.3` e sai com código 0 **em qualquer caso** (`try/except BaseException`).
  - `merge_hooks(settings: dict, command: str) -> dict`: adiciona, em `settings["hooks"][evento]`, a entrada `{"hooks":[{"type":"command","command":command,"timeout":5}]}` pra `UserPromptSubmit`, `Stop` e `Notification`. Não mexe no resto e não duplica: considera nossa qualquer entrada cujo `command` contém `miniclaude.hook`, e substitui ela.
  - `python -m miniclaude.install_hooks [--uninstall]`: `command = f'"{sys.executable}" -m miniclaude.hook'`. Faz backup em `settings.json.bak-<AAAAMMDD-HHMMSS>` e escreve com `indent=2`. Se o `settings.json` não existir, cria.

- [ ] **Step 1: Testes que falham**

```python
def test_hook_exits_zero_fast_when_daemon_down():
    t = time.monotonic()
    r = subprocess.run([sys.executable, "-m", "miniclaude.hook"], input=b'{"hook_event_name":"Stop"}')
    assert r.returncode == 0 and time.monotonic() - t < 2.0

def test_hook_exits_zero_on_garbage_stdin(): ...

def test_merge_preserves_existing_and_is_idempotent():
    s = {"enabledPlugins": {"x": True}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}
    once = merge_hooks(copy.deepcopy(s), "py -m miniclaude.hook")
    twice = merge_hooks(copy.deepcopy(once), "py -m miniclaude.hook")
    assert once == twice and once["enabledPlugins"] == {"x": True}
    assert len(once["hooks"]["Stop"]) == 2

def test_uninstall_removes_only_ours(): ...
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: Claude Code hook and safe settings.json installer`.
- (Rodar o instalador no `settings.json` real fica pra Task 9, com o aparelho montado.)

### Task 7: Lógica do firmware (testada no PC)

**Files:**
- Create: `firmware/platformio.ini` com os ambientes `esp32dev` (`framework = arduino`, `monitor_speed = 115200`, `lib_deps = olikraus/U8g2, bblanchon/ArduinoJson@^7`) e `native` (`platform = native`, `lib_deps = bblanchon/ArduinoJson@^7`, `test_framework = unity`, `build_src_filter = -<*>`)
- Create: `firmware/lib/core/` (C++ puro, sem Arduino): `format.h/.cpp`, `button.h/.cpp`, `device_state.h/.cpp`
- Test: `firmware/test/test_core/test_main.cpp`

**Interfaces:**
- Produces:
  - `std::string format_tokens(uint64_t t)`: `<1000` → `"999"`; `<1e6` → `"12,3k"`; senão `"1,2M"` (uma casa decimal, vírgula, arredondando pra baixo).
  - `std::string format_duration(int32_t s)`: `<0` → `"--"`; `<3600` → `"42m"`; senão `"1h42"` (minutos com 2 dígitos).
  - `std::string format_pct(int16_t p)`: `-1` (ausente) → `"--%"`; senão `"78%"`, limitado a 0..100.
  - `enum class ButtonEvent { None, Short, Long }`; `class Button { ButtonEvent update(uint32_t now_ms, bool pressed); }`: debounce de 30 ms; `Long` dispara uma vez ao chegar a 1500 ms segurando; `Short` dispara ao soltar se ficou < 1500 ms.
  - `struct Alert { char kind; /* 'd' ou 'w' */ char proj[17]; char sid[9]; }`
  - `struct DeviceState { int16_t h5=-1, wk=-1; uint64_t tok=0; int32_t rst=-1; char now_state='i'; int64_t epoch_at_ms=0; uint32_t epoch_set_ms=0; int32_t tz=0; uint32_t last_msg_ms=0; Alert queue[4]; uint8_t qlen=0; bool apply(const char* json_line, uint32_t now_ms); void ack(); const Alert* current() const; }`
    - `apply`: atualiza os campos conforme o `t`; `null` vira -1; `alert` entra no fim da fila (descarta o mais antigo se estiver cheia; se já houver alerta do mesmo `sid`, substitui); `clear` remove os alertas com aquele `sid`; atualiza `last_msg_ms`; JSON inválido → `false` sem mudar nada.
    - `ack()`: remove o primeiro da fila.
    - `now.state`: `working` → `'w'`, `idle` → `'i'`, `waiting` → `'a'`.

- [ ] **Step 1: Testes que falham (Unity)**, com os valores: `format_tokens(1234567)=="1,2M"`, `format_tokens(12345)=="12,3k"`, `format_duration(6120)=="1h42"`, `format_duration(300)=="5m"`, `format_pct(-1)=="--%"`. Button: apertado 10 ms e solto → `None`; apertado 100 ms e solto → `Short`; segurado 1600 ms → exatamente um `Long` e nenhum `Short` ao soltar. DeviceState: `{"t":"usage","h5":null,...}` → `h5==-1`; dois alertas de sids diferentes → `qlen==2`; `clear` do primeiro sid → `qlen==1` e o `current()` é o segundo; 5 alertas → `qlen==4`; `ack()` tira o primeiro; `"lixo"` → `false`; `{"t":"now","state":"working"}` → `now_state=='w'`.
- [ ] **Step 2:** `cd firmware; pio test -e native` → FAIL.
- [ ] **Step 3:** Implementar. **Step 4:** `pio test -e native` → PASS.
- [ ] **Step 5:** Commit `feat(firmware): formatting, button and device state core`.

### Task 8: Firmware no ESP32 (tela, buzzer, LED) + esquema de ligação

**Files:**
- Create: `firmware/include/config.h` (pinos da Global Constraints, `LED_COMMON_ANODE 0`, `SERIAL_BAUD 115200`, `PC_TIMEOUT_MS 15000`, `MUTE_MS 3600000`)
- Create: `firmware/src/main.cpp`, `firmware/src/ui.h/.cpp`, `firmware/src/feedback.h/.cpp`
- Create: `pc/miniclaude/fake_sender.py`
- Create: `docs/wiring.md`

**Interfaces:**
- Consumes: `lib/core` (Task 7), protocolo (Task 1).
- Produces:
  - `ui`: `void ui_draw(U8G2&, const DeviceState&, uint32_t now_ms, bool muted, bool flash_inverted)`.
    - Barra de status (y 0–15, fonte `u8g2_font_6x12_tf`): nome da tela à esquerda; à direita `HH:MM` (de `epoch` + `tz` + tempo passado desde `epoch_set_ms`), um sino riscado se estiver silenciado e `PC?` se `now - last_msg_ms > PC_TIMEOUT_MS`.
    - Tela Uso (conteúdo y 16–63), três linhas: `5h` + barra de 60 px + `format_pct`; `Sem` + barra + pct; `Hoje <format_tokens>  rst <format_duration>`. Barra vazia quando pct = -1.
    - Alerta (por cima): título na barra `PRONTO!` ou `ESPERANDO VOCE`; centro com o `proj`; embaixo `aperte o botao`. Inverte as cores a cada 500 ms.
    - Contra marcas na tela: o conteúdo desloca 0–2 px em x, mudando a cada 60 s.
  - `feedback`: `void feedback_update(const DeviceState&, uint32_t now_ms, bool muted)`.
    - `done`: dois bipes de 2000 Hz × 80 ms (com 80 ms entre eles), repetindo a cada 2 s; LED verde (0,255,0).
    - `waiting`: um bipe de 600 Hz × 400 ms a cada 2 s; LED laranja (255,80,0).
    - Sem alerta: se `now_state=='w'` (working), azul respirando (0..40, período de 3 s); senão LED apagado.
    - `muted` corta só o som.
  - `main.cpp`: lê a serial linha a linha (buffer de 512 bytes; linha maior é descartada) → `state.apply`. Botão: `Short` com alerta → `state.ack()` e manda `{"t":"ack"}`; `Short` sem alerta → próxima tela (só uma nesta fase). `Long` → liga/desliga silêncio. No boot manda `{"t":"hello","fw":"0.1"}`. Redesenha a cada 50 ms.
  - `fake_sender.py`: `python -m miniclaude.fake_sender [--port COMx]` manda `usage` (78/31/1234567/6120), `time` e, depois de 5 s, um `alert done`; depois de mais 10 s, um `alert waiting`; imprime os `ack` recebidos.
  - `docs/wiring.md`: tabela de ligações:
    - OLED: VCC→3V3, GND→GND, SDA→21, SCL→22.
    - Botão: 4↔GND.
    - Buzzer passivo: + →25, − →GND.
    - LED RGB: R/G/B → 26/27/14, cada um com resistor de 220 Ω; pino comum → GND (catodo comum) ou 3V3 (anodo comum, e aí `LED_COMMON_ANODE 1`).
    - Como descobrir o tipo do LED: ligar o pino comum no GND; se nenhuma cor acender, é anodo comum.

- [ ] **Step 1:** `pio run -e esp32dev` → compila sem erro.
- [ ] **Step 2:** Pedir ao usuário pra montar seguindo `docs/wiring.md` e plugar. Rodar `pio run -e esp32dev -t upload`.
- [ ] **Step 3:** `python -m miniclaude.fake_sender`. Pedir ao usuário pra confirmar:
  - a tela de Uso aparece com 78%, 31%, `1,2M`, `rst 1h42`;
  - o alerta pisca, apita e acende o LED verde;
  - o botão confirma e o `ack` aparece no terminal;
  - o segundo alerta tem som e cor diferentes;
  - segurar o botão silencia e o sino aparece riscado.

  Também anotar se o OLED é de duas cores.
- [ ] **Step 4:** Commit `feat(firmware): usage screen, alerts, buzzer, LED and wiring guide`.

### Task 9: Ponta a ponta com o Claude Code real

**Files:**
- Create: `README.md` (montar, gravar o firmware, `pip install -e pc`, `python -m miniclaude.install_hooks`, `python -m miniclaude --connect-account`, `python -m miniclaude`)

- [ ] **Step 1:** Rodar `python -m miniclaude.install_hooks`. Conferir que o `settings.json` mantém tudo o que já tinha, que o backup foi criado e que os 3 eventos apontam pra `miniclaude.hook`.
- [ ] **Step 2:** `python -m miniclaude --connect-account`, responder `s`, deixar rodando.
- [ ] **Step 3:** Pedir ao usuário pra mandar uma mensagem curta numa sessão do app (ex.: "diga oi"). Esperado: quando o Claude terminar, o aparelho mostra `PRONTO!` com o nome do projeto e apita até apertar o botão.
- [ ] **Step 4:** Pedir algo que precise de permissão (numa sessão sem bypass). Esperado: alerta `ESPERANDO VOCE` com o som grave e o LED laranja.
- [ ] **Step 5:** Conferir que "Hoje" bate com o `TokenTally` e que a porcentagem de 5h está perto do que o app mostra em Uso (ou `--%`, se a Task 3 não achou o token).
- [ ] **Step 6:** Fechar o daemon e mandar uma mensagem no app. O Claude responde normal, sem atraso perceptível, e o aparelho mostra `PC?` depois de 15 s.
- [ ] **Step 7:** Commit `docs: README and end-to-end verification`.
