# MiniClaude — telas Sessões, Agora e Ritmo (design curto, aprovado)

**Por quê:** bater o olho no aparelho e saber quem precisa de você, o que o Claude está fazendo e se o limite vai estourar.

**Ciclo do clique:** Uso → Sessões → Agora → Ritmo → Uso (bipe curto). Com alerta na tela, o clique confirma o alerta (como hoje).

**Sessões:** até 3 sessões com atividade mais recente. Símbolo + nome + tempo no estado: `>` trabalhando, `!` esperando, `*` pronto, `-` parado. Fonte: eventos dos ganchos desde que o programa abriu. Some depois de 2 h parada.

**Agora:** sessão com atividade mais recente: nome, ação atual e "ha Xm". Ação = última `tool_use` do transcript, lida incrementalmente:
- Bash/PowerShell → `description`, ou o começo do comando;
- Edit/Write → "Editando <arquivo>";
- Read → "Lendo <arquivo>";
- Agent → "Ajudante: <description>";
- outros → nome da ferramenta.

Parada → "Parado".

**Ritmo:**
- linha 1: "5h: 22% (+9%/h)";
- linha 2: previsão linear da última meia hora, "Bate 100% as HH:MM" ou "Nao bate ate o reset" ("calculando..." sem dados);
- linha 3: "Semana 18% · <dia> HHh" (reset semanal no horário local).

**Divisão:** o PC monta os textos prontos (sem acento, ≤ 21 letras por linha); o firmware só desenha.

**Mensagens novas:**
- `{"t":"sessions","items":[{"n","s","ago"}]}`;
- `{"t":"now",...,"n","act","since"}`;
- `{"t":"pace","l1","l2","l3"}`.

**Não faz:** histórico entre reinícios do programa; gancho novo (custaria ~160 ms por ferramenta).

## Abordagens
1. **Textos prontos no PC, firmware só desenha** (escolhida): muda frase sem regravar a placa.
2. Dados crus pro firmware formatar: mais lógica em C++ e mais regravações. Descartada.
3. Gancho `PreToolUse` pra ação atual: atrasaria o Claude. Descartada; o transcript já tem a informação.
