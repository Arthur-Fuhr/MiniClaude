# MiniClaude — Fase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Plug and play no Windows. Você instala uma vez com um instalador normal, o MiniClaude fica na bandeja e inicia com o Windows, e na primeira vez que o aparelho é plugado aparece a janelinha "Conectar à sua conta do Claude?".

**Architecture:** Um ponto de entrada único (`miniclaude.cli`) com subcomandos, empacotado com PyInstaller em **dois executáveis na mesma pasta**:
- `MiniClaude.exe` (janela, sem console): bandeja + daemon numa thread.
- `miniclaude-hook.exe` (console): o gancho, que precisa de stdin.

O instalador Inno Setup (por usuário, sem admin) copia a pasta, roda `MiniClaude.exe install` (que instala os ganchos e liga o início com o Windows) e, ao desinstalar, roda `MiniClaude.exe uninstall`. A configuração e o log saem de `pc/` e vão pra `%APPDATA%\MiniClaude`.

**Tech Stack:** Python 3.11, pystray + Pillow (bandeja), tkinter (janela), winreg (início com o Windows), PyInstaller (onedir), Inno Setup 6.

**Spec:** `docs/superpowers/specs/2026-12-04-miniclaude-design.md` (seção "Experiência plug and play")

## Global Constraints

- Sem admin: instala em `{localappdata}\Programs\MiniClaude` com `PrivilegesRequired=lowest`.
- Configuração e log em `%APPDATA%\MiniClaude\` (`config.toml`, `miniclaude.log`). A variável `MINICLAUDE_HOME` substitui esse caminho (testes).
- Início com o Windows: valor `MiniClaude` em `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- Consentimento: a conta só é lida depois do clique em **Conectar**. A pergunta aparece uma vez (`account_asked = true`) e pode ser refeita pelo menu.
- Login: se `~/.claude/.credentials.json` não tiver `claudeAiOauth`, o Conectar roda `claude auth login` num console novo. Se o `claude` não estiver instalado, a janela explica isso e a tela segue com `--%`.
- O gancho continua obedecendo à regra da Fase 1: sai sempre com código 0 e tem timeout de 0,15 s. Com o exe congelado, o gancho precisa terminar em < 0,5 s com o daemon desligado.
- O instalador dos ganchos reconhece como nossos os comandos que contêm `miniclaude.hook` **ou** `miniclaude-hook`, assim troca os ganchos de dev pelos do exe sem duplicar.
- Textos da interface em português.

## Review Focus

- Instalar por cima de uma instalação de dev (ganchos `python -m miniclaude.hook` já no settings.json) → fica só o gancho do exe (teste na Task 2).
- Dois MiniClaude abertos (o do início com o Windows e um aberto à mão) → o segundo avisa e sai, sem brigar pela porta (Task 5 reaproveita o bind exclusivo da Fase 1; verificação manual na Task 7).
- O usuário clica "Agora não" → a pergunta não volta a cada plug, mas o menu da bandeja oferece "Conectar conta do Claude…" (teste na Task 4).
- Desinstalar → remove os ganchos e o início com o Windows, e não mexe no resto do settings.json (Task 7).
- `claude` não instalado → o Conectar não quebra e explica (teste na Task 3).

---

### Task 1: Pasta da aplicação e configuração

**Files:**
- Create: `pc/miniclaude/paths.py`
- Modify: `pc/miniclaude/config.py` (`DEFAULT_PATH` → `paths.config_path()`; novo campo `account_asked`)
- Test: `pc/tests/test_paths.py`, ajustar `pc/tests/test_hook_server.py::test_config_defaults_and_roundtrip`

**Interfaces:**
- Produces:
  - `app_dir() -> Path`: `MINICLAUDE_HOME`, ou então `%APPDATA%/MiniClaude`, criada se não existir.
  - `config_path() -> Path`, `log_path() -> Path`.
  - `config.DEFAULTS = {"port": "", "account_connected": False, "account_asked": False}`. `load_config(path=None)` / `save_config(path, cfg)` com `path=None` usam `config_path()`.

- [ ] **Step 1:** Testes que falham:
  - `app_dir` respeita `MINICLAUDE_HOME` e cria a pasta;
  - roundtrip do config com `account_asked`;
  - config antigo sem `account_asked` carrega como `False`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** `python -m pytest pc -q` → tudo verde.
- [ ] **Step 5:** Commit `feat: app data folder for config and log`.

### Task 2: Ponto de entrada único e comando do gancho

**Files:**
- Create: `pc/miniclaude/cli.py`
- Modify: `pc/miniclaude/__main__.py` (chama `cli.main`), `pc/miniclaude/install_hooks.py` (`hook_command`, `_is_ours`)
- Test: `pc/tests/test_cli.py`, `pc/tests/test_hook.py`

**Interfaces:**
- Produces:
  - `cli.main(argv: list[str] | None = None) -> int` com os subcomandos:
    - `tray` (padrão quando congelado);
    - `run [--connect-account] [-v] [--log F]`: o daemon de terminal da Fase 1, padrão quando não congelado;
    - `hook`;
    - `install` (ganchos + início com o Windows);
    - `uninstall`;
    - `install-hooks [--uninstall]`;
    - `fake-sender [--port]`.
  - `install_hooks.hook_command(exe: str, frozen: bool = False) -> str`:
    - congelado → `'"<dir>\\miniclaude-hook.exe"'`, onde `<dir>` é a pasta de `exe`;
    - senão → `'"<exe>" -P -m miniclaude.hook'` (comportamento da Fase 1).
  - `install_hooks.MARKERS = ("miniclaude.hook", "miniclaude-hook")`.

- [ ] **Step 1:** Testes que falham:
  - `hook_command("C:/A/MiniClaude.exe", frozen=True) == '"C:/A\\miniclaude-hook.exe"'`. Usar `os.path.join` e conferir com o mesmo `join` no teste.
  - `merge_hooks` por cima de um settings com gancho de dev (`python -P -m miniclaude.hook`) deixa só o comando novo em cada evento.
  - `cli.main(["install-hooks"])` com `SETTINGS` monkeypatched pra `tmp_path` instala.
  - `cli.main(["hook"])` com stdin vazio retorna 0.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. Atualizar o `README.md` pra `python -m miniclaude run` e `python -m miniclaude install-hooks`. **Step 4:** PASS (suíte toda).
- [ ] **Step 5:** Commit `feat: single CLI entry point; hook command for packaged exe`.

### Task 3: Início com o Windows e login da conta

**Files:**
- Create: `pc/miniclaude/autostart.py`, `pc/miniclaude/account.py`
- Test: `pc/tests/test_autostart.py`, `pc/tests/test_account.py`

**Interfaces:**
- Produces:
  - `autostart.enable(command: str, key=RUN_KEY) -> None`, `disable(key=RUN_KEY) -> None`, `is_enabled(key=RUN_KEY) -> bool`, com `RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"`, no HKCU, valor `"MiniClaude"`. Os testes usam `key=r"Software\MiniClaudeTest\Run"` e apagam a chave no fim.
  - `account.has_login(claude_dir: Path) -> bool`: o arquivo tem `claudeAiOauth.refreshToken`.
  - `account.start_login(which=shutil.which, popen=subprocess.Popen) -> bool`: se achar `claude`, roda `[claude, "auth", "login"]` com `creationflags=CREATE_NEW_CONSOLE` e retorna `True`; senão `False`.

- [ ] **Step 1:** Testes que falham:
  - enable → is_enabled True → valor salvo igual ao comando → disable → False;
  - disable sem valor não quebra;
  - `has_login` com e sem `refreshToken`;
  - `start_login` sem `claude` → `False` e popen não chamado;
  - com `claude` → popen chamado com `[path, "auth", "login"]`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: start with Windows and Claude login helpers`.

### Task 4: Status do daemon e decisão de perguntar

**Files:**
- Modify: `pc/miniclaude/daemon.py`
- Create: `pc/miniclaude/app_state.py`
- Test: `pc/tests/test_daemon.py`, `pc/tests/test_app_state.py`

**Interfaces:**
- Produces:
  - `Daemon.status() -> dict`: `{"connected": bool, "h5": int|None, "wk": int|None, "tok": int}`. `connected` vem de `link.connected` (FakeLink ganha o atributo).
  - `Daemon.set_token_getter(fn) -> None`: troca a fonte do login em tempo de execução e força uma nova consulta no próximo tick.
  - `app_state.should_ask(cfg: dict, connected: bool) -> bool`: `connected and not cfg["account_asked"]`.
  - `app_state.apply_answer(cfg: dict, connect: bool) -> dict`: `account_asked=True`, `account_connected=connect`.

- [ ] **Step 1:** Testes que falham:
  - `status()` reflete os limites após um tick;
  - `set_token_getter` faz o próximo tick chamar `fetch` mesmo antes de 60 s;
  - `should_ask` em todas as combinações;
  - `apply_answer(False)` → não pergunta de novo.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: daemon status and first-plug consent state`.

### Task 5: Bandeja e janela "Conectar"

**Files:**
- Create: `pc/miniclaude/tray.py`, `pc/miniclaude/connect_window.py`, `pc/miniclaude/icon.py`
- Modify: `pc/pyproject.toml` (deps `pystray`, `Pillow`; extra `build` = `pyinstaller`)
- Test: `pc/tests/test_icon.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces:
  - `icon.make_icon(connected: bool) -> PIL.Image.Image`: quadrado arredondado 64×64, laranja `#D97757` se conectado e cinza `#888780` se não, com um "C" branco no centro.
  - `connect_window.ask(has_claude_cli: bool) -> bool`: janela tkinter modal, sempre por cima, com título "MiniClaude conectado" e texto "Conectar à sua conta do Claude para ver o limite do plano (5h e semanal)?". Botões **Conectar** (retorna True) e **Agora não** (False). Se `has_claude_cli` for False, mostra uma linha extra: "Precisa do Claude Code de terminal (comando `claude`)".
  - `tray.run_tray() -> int`:
    - sobe o hook server (porta ocupada → `messagebox` "O MiniClaude já está aberto" e sai com 1);
    - roda `Daemon.safe_tick` numa thread a cada 0,2 s;
    - a cada 2 s atualiza o ícone e o título (`MiniClaude — conectado · 5h 9%`) e confere `should_ask`; se for preciso, abre a janela numa thread própria;
    - no Conectar: `apply_answer`, `start_login()` se não houver login, e `daemon.set_token_getter(TokenStore(...).get)`;
    - menu:
      - linhas de status, desativadas;
      - "Conectar conta do Claude…" ou "Desconectar conta";
      - "Iniciar com o Windows", com marca, alternando `autostart`;
      - "Abrir log";
      - "Sair".
    - Log em `paths.log_path()`.

- [ ] **Step 1:** Teste que falha: `make_icon(True)` é 64×64 RGBA, com pixel central branco e um pixel da borda interna laranja; `make_icon(False)` cinza.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar os três módulos. **Step 4:** PASS na suíte.
- [ ] **Step 5 (manual):** parar o daemon pythonw atual, rodar `python -m miniclaude tray` e conferir:
  - o ícone aparece na bandeja;
  - o menu funciona;
  - com o aparelho plugado e `account_asked=false` (config novo em `%APPDATA%`), a janela aparece; Conectar faz a porcentagem aparecer na tela.
- [ ] **Step 6:** Commit `feat: system tray app with first-plug Conectar window`.

### Task 6: Empacotamento e instalador

**Files:**
- Create: `packaging/miniclaude.spec`, `packaging/installer.iss`, `packaging/build.ps1`, `packaging/entry_tray.py`, `packaging/entry_hook.py`
- Modify: `.gitignore` (`packaging/build/`, `packaging/dist/`, `packaging/Output/`)

**Interfaces:**
- `entry_tray.py`: `sys.exit(cli.main(sys.argv[1:] or ["tray"]))`. `entry_hook.py`: `miniclaude.hook.main(); sys.exit(0)`.
- `miniclaude.spec`: duas `Analysis` e dois `EXE`, `MiniClaude` (`console=False`) e `miniclaude-hook` (`console=True`), num único `COLLECT` chamado `MiniClaude` (onedir).
- `installer.iss`:
  - `AppName=MiniClaude`, `DefaultDirName={localappdata}\Programs\MiniClaude`, `PrivilegesRequired=lowest`;
  - atalho no Menu Iniciar;
  - `[Run]`: `MiniClaude.exe install` (escondido) e depois `MiniClaude.exe` (`nowait postinstall`);
  - `[UninstallRun]`: `MiniClaude.exe uninstall`;
  - antes de instalar ou desinstalar, fecha um `MiniClaude.exe` aberto com `taskkill /IM MiniClaude.exe /F`, via `[InstallDelete]`/`[Code]` ou `[UninstallRun]` com `RunOnceId`.
- `build.ps1`: `pyinstaller packaging/miniclaude.spec --noconfirm` e depois `ISCC packaging/installer.iss`, gerando `packaging/Output/MiniClaude-Setup.exe`.

- [ ] **Step 1:** `pip install -e "pc[build]"` e instalar o Inno Setup (`winget install JRSoftware.InnoSetup`, com a autorização do usuário).
- [ ] **Step 2:** `powershell packaging/build.ps1` → os dois exes em `packaging/dist/MiniClaude/` e `MiniClaude-Setup.exe` gerado.
- [ ] **Step 3:** Medir o gancho congelado com o daemon desligado: `echo {} | miniclaude-hook.exe` → código 0 em < 0,5 s (melhor de 3).
- [ ] **Step 4:** Commit `build: PyInstaller bundle and Inno Setup installer`.

### Task 7: Instalação real e verificação

- [ ] **Step 1:** Parar o daemon pythonw de dev. Rodar `MiniClaude-Setup.exe` (o usuário clica em próximo, próximo).
- [ ] **Step 2:** Conferir:
  - os ganchos no settings.json apontam pro `miniclaude-hook.exe`, sem sobras de dev;
  - existe o valor `Run\MiniClaude`;
  - o ícone aparece na bandeja.
- [ ] **Step 3:** Desplugar e plugar o aparelho → o ícone muda de cinza pra laranja. Na primeira vez a janela Conectar aparece (config novo) → clicar Conectar → a porcentagem aparece.
- [ ] **Step 4:** Mandar uma mensagem numa sessão nova do Claude → apita.
- [ ] **Step 5:** Abrir `MiniClaude.exe` de novo à mão → aviso "já está aberto".
- [ ] **Step 6:** Atualizar o `README.md` (instalação pelo `MiniClaude-Setup.exe`, a parte de dev continua). Commit `docs: installer instructions`.
- [ ] **Step 7:** O teste de reinício do PC fica com o usuário: depois de reiniciar, o ícone aparece sozinho.
