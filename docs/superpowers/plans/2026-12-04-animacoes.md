# Animações — plano curto (design aprovado no chat em 2026-12-04)

**Goal:** dar vida à tela: entrada animada, tela de "sem conexão", troca de tela deslizando, barras e números animados, spinner nas sessões, bonequinho digitando ou dormindo, Ritmo piscando quando vai estourar, "esperando você" com o bonequinho acenando.
**Spec:** este arquivo + a conversa (aprovado). Base: branch `telas`.

## Prioridade do que aparece
entrada (2,5 s) > sem conexão (sem mensagem do PC há > 15 s ou nunca) > alerta > tela do ciclo.

## PC (pequeno)
1. `usage_msg(..., nl=False)` → `"nl":true` quando não há login; o Daemon manda `nl=self._no_login`.
2. `PaceTracker.lines` → `pace_msg(l1,l2,l3, warn)`: `warn` é verdadeiro quando a projeção bate 100% em menos de 30 min.
- Testes: protocolo, pace (warn com projeção curta e longa), daemon (nl).

## Firmware
3. `lib/core/anim.h/.cpp` (puro, testável):
   - `float approach(float cur, float target, float k)`
   - `char spinner_char(uint32_t now)` (|/-\, 150 ms)
   - `int slide_offset(uint32_t now, uint32_t start, uint32_t dur)` (128→0, ease-out)
   - `uint8_t typed_chars(uint32_t now, uint32_t start, uint32_t ms_per_char, uint8_t len)`
   - `bool pc_connected(const DeviceState&, uint32_t now)`
   - testes nativos de cada um.
4. `DeviceState`: `no_login` (usage `nl`) e `pace_warn` (pace `warn`), com testes.
5. Mascote (`mascot.cpp`): `mascot_sleep`, `mascot_wave` (com "?" quicando) e `mascot_typing` (pequeno, 12 px).
6. `ui.cpp`:
   - `ui_boot(g, t)`: queda + quique, "MiniClaude" digitado, barra;
   - tela "SEM CONEXAO" com o bonequinho dormindo e 3 linhas de instrução;
   - Uso: barras e números suavizados; com `no_login`, dica de conectar a conta;
   - Sessões: spinner em `w`, `!` piscando;
   - Agora: reticências animadas e mascote digitando ou dormindo;
   - Ritmo: linha 2 pisca com `warn`;
   - "esperando você": mascote acenando, sem inverter a tela;
   - deslize na troca de tela.
7. `main.cpp`: entrada sem bloquear (lê a serial durante a animação), `slide_start` no clique. `feedback_boot(t)`: LED arco-íris na entrada.
8. Build, gravar, gerar o instalador (PC mudou), conferir com o usuário.
