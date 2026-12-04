#pragma once
#include <cstdint>

// Configurações do aparelho (tela "CONFIG"), navegadas só com o botão:
//   tela CONFIG  --segurar-->  lista
//   lista: clique desce o cursor; segurar entra na opção (ou sai, em "Voltar")
//   opção: clique muda o valor; segurar confirma (salva) e volta pra lista
//
// Pra acrescentar uma opção: novo id antes de SET_COUNT e uma linha em settings.cpp
// (nome, chave de gravação, valores e valor padrão). Menu, tela e gravação já usam a tabela.
enum SettingId : uint8_t { SET_VOLUME = 0, SET_COUNT };

struct Settings {
    uint8_t v[SET_COUNT];  // índice do valor escolhido em cada opção
    Settings();            // valores padrão
    bool sound_on() const { return v[SET_VOLUME] != 0; }
};

const char* setting_label(uint8_t id);               // "Volume"
const char* setting_key(uint8_t id);                 // chave na memória (NVS): "volume"
uint8_t setting_options(uint8_t id);                 // quantos valores a opção tem
const char* setting_value_text(uint8_t id, uint8_t value);  // "Ligado"
// Valor lido da memória: fora da faixa (memória vazia/estragada) vira o padrão.
uint8_t setting_sanitize(uint8_t id, int value);

class SettingsMenu {
public:
    static constexpr uint8_t ITEMS = SET_COUNT + 1;  // + "Voltar" no fim
    static constexpr uint8_t BACK = SET_COUNT;
    static constexpr uint32_t TIMEOUT_MS = 60000;    // 1 min parado: fecha sem salvar

    enum class Mode : uint8_t { Closed, List, Edit };
    enum class Action : uint8_t { None, Saved, Exit };

    void open(uint32_t now_ms);
    void close() { mode_ = Mode::Closed; }
    // Clique: lista = desce o cursor (volta ao topo depois do último); opção = muda o valor.
    Action click(uint32_t now_ms);
    // Segurar: lista = entra na opção ou sai ("Voltar"); opção = grava em `s` e volta.
    Action hold(Settings& s, uint32_t now_ms);
    // Fecha sozinho depois de TIMEOUT_MS sem botão. Devolve true se fechou agora.
    bool update(uint32_t now_ms);

    bool is_open() const { return mode_ != Mode::Closed; }
    Mode mode() const { return mode_; }
    uint8_t cursor() const { return cursor_; }
    uint8_t draft() const { return draft_; }  // valor sendo escolhido (modo opção)

private:
    Mode mode_ = Mode::Closed;
    uint8_t cursor_ = 0;
    uint8_t draft_ = 0;
    uint32_t last_ms_ = 0;
};

// Primeira linha visível de uma lista com `rows` linhas na tela, mantendo o cursor à vista.
uint8_t list_first_visible(uint8_t cursor, uint8_t count, uint8_t rows);
