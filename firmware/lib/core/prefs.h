#pragma once
#include <cstdint>

// Ajustes de cada app (os gerais ficam em settings.h). Abrem segurando 3 s dentro do app
// ou no ícone dele no menu. Lista igual à das Configurações:
//   clique desce o cursor / muda o valor; segurar entra / confirma (grava) / sai em "Voltar".
// Gravados na memória que não apaga com a chave "<app>_<opção>" (ex.: "cl_descanso").

struct OptionDef {
    const char* label;   // "Descanso"
    const char* key;     // "descanso" (id do app + "_" + isto: até 15 letras)
    uint8_t count;
    const char* values[4];
    uint8_t def;
    const char* old_key; // chave antiga (de antes dos ajustes por app) pra aproveitar; ou nullptr
};

struct AppPrefs {
    static constexpr uint8_t MAX = 4;
    const char* id;          // "cl", "cs", "mu"
    const OptionDef* defs;
    uint8_t n;
    uint8_t v[MAX];          // valor escolhido em cada opção
};

extern AppPrefs PREFS_CLAUDE;
extern AppPrefs PREFS_CS2;
extern AppPrefs PREFS_MUSIC;

void prefs_reset_all();                                     // tudo no padrão
int prefs_find(const AppPrefs& p, const char* key);         // índice da opção, -1 se não tem
uint8_t prefs_sanitize(const AppPrefs& p, uint8_t i, int value);  // fora da faixa = padrão
void prefs_nvs_key(const AppPrefs& p, uint8_t i, char* out, unsigned n);

// O que os ajustes querem dizer.
uint32_t prefs_sleep_ms(const AppPrefs& p);  // "Descanso" do app (0 = nunca); sem: 5 min
uint32_t claude_done_timeout_ms();           // "Pronto some" (0 = nunca)
bool claude_led_outside();                   // fora do app Claude o LED avisa? (senão nada)
bool cs2_bomb_beep_on();                     // bip da bomba
bool music_screen_on_playing();              // tocando, a tela não dorme

class PrefsMenu {
public:
    static constexpr uint32_t TIMEOUT_MS = 60000;  // 1 min parado: fecha sem salvar
    enum class Action : uint8_t { None, Saved, Exit };

    void open(AppPrefs& p, uint32_t now_ms);
    void close() { p_ = nullptr; }
    Action click(uint32_t now_ms);
    Action hold(uint32_t now_ms);
    bool update(uint32_t now_ms);  // true se fechou agora (tempo esgotado)

    bool is_open() const { return p_ != nullptr; }
    bool editing() const { return editing_; }
    uint8_t cursor() const { return cursor_; }
    uint8_t item_count() const { return p_ ? p_->n + 1 : 0; }  // opções + Voltar
    const char* item_label(uint8_t i) const;
    const char* item_value(uint8_t i) const;  // nullptr no "Voltar"
    const AppPrefs* prefs() const { return p_; }

private:
    AppPrefs* p_ = nullptr;
    uint8_t cursor_ = 0;
    uint8_t draft_ = 0;
    bool editing_ = false;
    uint32_t last_ms_ = 0;
};
