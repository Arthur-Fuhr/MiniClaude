#pragma once
#include <cstdint>

// Configurações gerais do aparelho (app "Configuracoes"): só o que vale pro aparelho todo.
// O que é de cada app (descanso, alertas, bip da bomba...) fica nos ajustes do app (prefs.h).
// Navegadas só com o botão:
//   tela CONFIG  --segurar-->  lista
//   lista: clique desce o cursor; segurar entra na opção (ou em "Extras", ou sai em "Voltar")
//   opção: clique muda o valor; segurar confirma (salva) e volta pra lista
//   Extras: lista com o jogo do pulo, as Musiquinhas e "Voltar"
//
// Pra acrescentar uma opção: novo id antes de SET_COUNT e uma linha em settings.cpp
// (nome, chave de gravação, valores e valor padrão). Menu, tela e gravação já usam a tabela.
enum SettingId : uint8_t {
    SET_VOLUME = 0,  // Desligado / Ligado
    SET_BRILHO,      // Baixo / Medio / Alto
    SET_LUZ,         // LED: Desligada / Fraca / Media / Forte
    SET_COUNT
};

struct Settings {
    uint8_t v[SET_COUNT];  // índice do valor escolhido em cada opção
    Settings();            // valores padrão
    bool sound_on() const { return v[SET_VOLUME] != 0; }
    bool led_on() const { return v[SET_LUZ] != 0; }
    uint8_t led_level() const;         // força do LED (0 = apagado .. 255 = máximo)
    uint8_t contrast() const;          // contraste do OLED (0..255)
};

const char* setting_label(uint8_t id);               // "Volume"
const char* setting_key(uint8_t id);                 // chave na memória (NVS): "volume"
uint8_t setting_options(uint8_t id);                 // quantos valores a opção tem
const char* setting_value_text(uint8_t id, uint8_t value);  // "Ligado"
// Valor lido da memória: fora da faixa (memória vazia/estragada) vira o padrão.
uint8_t setting_sanitize(uint8_t id, int value);

class SettingsMenu {
public:
    // Página principal: as opções, depois "Conta", "Extras" e "Voltar".
    static constexpr uint8_t ACCOUNT = SET_COUNT;
    static constexpr uint8_t EXTRAS = SET_COUNT + 1;
    static constexpr uint8_t BACK = SET_COUNT + 2;
    static constexpr uint8_t ITEMS = SET_COUNT + 3;
    // Página Extras: o jogo, as musiquinhas e "Voltar".
    static constexpr uint8_t EXTRA_GAME = 0;
    static constexpr uint8_t EXTRA_TUNES = 1;
    static constexpr uint8_t EXTRA_BACK = 2;
    static constexpr uint8_t EXTRA_ITEMS = 3;
    static constexpr uint32_t TIMEOUT_MS = 60000;    // 1 min parado: fecha sem salvar

    enum class Mode : uint8_t { Closed, List, Edit };
    enum class Page : uint8_t { Main, Extras };
    enum class Action : uint8_t { None, Saved, Exit, Game, Tunes, Account };

    void open(uint32_t now_ms);
    void close() { mode_ = Mode::Closed; }
    // Clique: lista = desce o cursor (volta ao topo depois do último); opção = muda o valor.
    Action click(uint32_t now_ms);
    // Segurar: lista = entra na opção / Extras / jogo, ou volta; opção = grava em `s` e volta.
    Action hold(Settings& s, uint32_t now_ms);
    // Fecha sozinho depois de TIMEOUT_MS sem botão. Devolve true se fechou agora.
    bool update(uint32_t now_ms);
    void touch(uint32_t now_ms) { last_ms_ = now_ms; }  // jogando: não fecha
    // Contas vindas do PC: quantas e qual está ativa (-1 = nenhuma). Em "Conta", o clique
    // passa pela lista e segurar devolve Action::Account com a escolhida em draft().
    void set_accounts(uint8_t count, int8_t active) { nacct_ = count; acct_active_ = active; }

    bool is_open() const { return mode_ != Mode::Closed; }
    Mode mode() const { return mode_; }
    Page page() const { return page_; }
    uint8_t cursor() const { return cursor_; }
    uint8_t draft() const { return draft_; }  // valor sendo escolhido (modo opção)
    uint8_t item_count() const { return page_ == Page::Main ? ITEMS : EXTRA_ITEMS; }
    const char* item_label(uint8_t i) const;
    // Item i é uma opção com valor (mostra o valor à direita)?
    bool item_is_setting(uint8_t i) const { return page_ == Page::Main && i < SET_COUNT; }

private:
    Mode mode_ = Mode::Closed;
    Page page_ = Page::Main;
    uint8_t cursor_ = 0;
    uint8_t nacct_ = 0;
    int8_t acct_active_ = -1;
    uint8_t draft_ = 0;
    uint32_t last_ms_ = 0;
};

// Primeira linha visível de uma lista com `rows` linhas na tela, mantendo o cursor à vista.
uint8_t list_first_visible(uint8_t cursor, uint8_t count, uint8_t rows);
