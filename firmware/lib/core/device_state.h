#pragma once
#include <cstdint>

#include "cs2.h"
#include "music.h"
#include "discord.h"
#include "teams.h"
#include "weather.h"
#include "home.h"
#include "monitor.h"

struct Alert {
    char kind;      // 'd' = pronto, 'w' = esperando você
    char proj[25];
    char sid[9];
    uint32_t at_ms; // quando chegou (some sozinho depois de ALERT_MAX_MS)
};

// Estado mais recente recebido do PC (protocolo em docs/superpowers/specs).
struct DeviceState {
    static constexpr uint8_t MAX_ALERTS = 4;
    static constexpr uint32_t ALERT_MAX_MS = 30000;  // "pronto"/"esperando" somem em 30 s

    int16_t h5 = -1, wk = -1;   // -1 = desconhecido
    uint64_t tok = 0;
    int32_t rst = -1;
    char now_state = 'i';       // 'w' trabalhando, 'i' parado, 'a' esperando
    int64_t epoch_at_ms = 0;    // epoch (s) recebido no momento epoch_set_ms
    uint32_t epoch_set_ms = 0;
    int32_t tz = 0;
    uint32_t last_msg_ms = 0;
    Alert queue[MAX_ALERTS] = {};
    uint8_t qlen = 0;

    // Telas Sessões / Agora / Ritmo: textos prontos vindos do PC (21 letras por linha).
    static constexpr uint8_t MAX_SESS = 3;
    static constexpr uint8_t LINE = 22;
    struct Session {
        char n[19];
        char s;         // 'w' trabalhando, 'a' esperando, 'd' pronto, 'i' parado
        int32_t ago;
    };
    Session sess[MAX_SESS] = {};
    uint8_t nsess = 0;
    char now_name[LINE] = "";
    char now_act[LINE] = "";
    int32_t now_since = 0;
    char pace[3][LINE] = {"", "calculando...", ""};
    bool no_login = false;   // PC sem login do Claude: Uso mostra como conectar
    bool pace_warn = false;  // bate 100% em menos de 30 min: Ritmo pisca

    // Limite renovou (5h ou semanal): conta quantas vezes, o aparelho bipa quando muda.
    uint8_t renew_count = 0;

    // Contas do PC (item "Conta" das Configurações): só id e nome curto.
    static constexpr uint8_t MAX_ACCT = 4;
    struct Account {
        char id[4];
        char n[13];
    };
    Account acct[MAX_ACCT] = {};
    uint8_t nacct = 0;
    int8_t acct_active = -1;  // índice em acct, -1 = nenhuma (conta desconectada)

    // Apps opcionais instalados no PC (bits APP_BIT_*): só esses aparecem no menu.
    uint8_t apps_on = 0;
    Cs2 cs2;
    Music music;
    Discord dc;  // app Discord (mensagem "dc")
    PcMon mon;  // app Monitor do PC
    Teams tm;   // app Teams (mensagem "tm")
    Weather wx; // app Clima (mensagem "wx")
    Home home;  // app Casa (mensagem "ha")

    // Pedido de permissão do Claude Code (mensagem "perm", ver pc/miniclaude/permission.py):
    // aparece por cima de tudo até o botão responder ou o tempo acabar.
    struct Perm {
        bool active = false;
        uint16_t id = 0;
        char tool[17] = "";
        char txt[101] = "";
        char q[22] = "";    // pergunta da faixa de cima ("Rodar este comando?")
        uint32_t start_ms = 0;
        uint32_t secs = 0;  // quanto o PC espera
    };
    Perm perm;

    // Pergunta de múltipla escolha do Claude (mensagem "ask", uma por vez). Itens do
    // carrossel: as opções, depois "Confirmar" (só se várias) e "Responder no PC".
    struct Ask {
        static constexpr uint8_t MAX_OPTS = 4;
        bool active = false;
        uint16_t id = 0;
        uint8_t i = 1, n = 1;      // pergunta i de n
        char q[61] = "";
        char h[13] = "";
        bool multi = false;
        char opts[MAX_OPTS][21] = {};
        uint8_t nopt = 0;
        uint8_t cursor = 0;
        uint8_t marked = 0;        // bits das opções marcadas (várias)
        uint32_t start_ms = 0;
        uint32_t secs = 0;
        uint8_t items() const { return nopt + (multi ? 2 : 1); }
        bool on_confirm() const { return multi && cursor == nopt; }
        bool on_pc() const { return cursor == items() - 1; }
    };
    Ask ask;
    bool ask_active(uint32_t now_ms) const {
        return ask.active && now_ms - ask.start_ms < ask.secs * 1000u;
    }
    bool perm_active(uint32_t now_ms) const {
        return perm.active && now_ms - perm.start_ms < perm.secs * 1000u;
    }

    bool apply(const char* json_line, uint32_t now_ms);
    void ack();
    // Tira da fila os alertas mais velhos que ALERT_MAX_MS. Devolve quantos tirou (o main
    // avisa o PC com um "ack" pra cada, igual ao clique).
    uint8_t expire_alerts(uint32_t now_ms);
    const Alert* current() const;

private:
    void remove_at(uint8_t i);
};
