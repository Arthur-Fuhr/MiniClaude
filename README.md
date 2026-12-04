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

## Programa do PC (Fase 1: pelo terminal)

```powershell
pip install -e pc
python -m miniclaude install-hooks      # liga os avisos do Claude Code (faz backup do settings.json)
python -m miniclaude run --connect-account  # pergunta se pode usar seu login do Claude pro limite do plano
python -m miniclaude run                # deixa rodando
```

- Testar só o aparelho, sem o Claude: `python -m miniclaude fake-sender`.
- Remover os ganchos: `python -m miniclaude install-hooks --uninstall`.

## Botão

- **Clique**: confirma o alerta (ou troca de tela).
- **Segurar 1,5 s**: silencia o apito por 1 hora (a tela continua piscando).

## Limite do plano (5h / semanal)

Vem de um endpoint **não documentado** da Anthropic e precisa do login OAuth do Claude Code em `~/.claude/.credentials.json`. O app desktop guarda o login dele em outro lugar, então sem isso a tela mostra `--%` e o resto funciona normal.

## Desenvolvimento

```powershell
pip install -e "pc[dev]"
python -m pytest pc
cd firmware; pio test -e native
```
