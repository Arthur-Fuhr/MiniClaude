#pragma once
#include <cstdint>

// Menu de apps (tela inicial, tipo celular): um ícone por vez.
//   menu:  clique = próximo app (o ícone novo entra deslizando da direita)
//          segurar = abre o app
//   app:   o botão é do app; quando ele pede pra sair, close() e o menu volta deslizando
// Só guarda qual app está na frente e quando mudou; desenhar fica com quem usa.
class AppLauncher {
public:
    static constexpr uint32_t SLIDE_MS = 200;

    explicit AppLauncher(uint8_t count) : count_(count) {}
    void click(uint32_t now_ms);  // menu: próximo app (volta ao primeiro depois do último)
    void hold(uint32_t now_ms);   // menu: abre o app da frente
    void close(uint32_t now_ms);  // app pediu pra sair: volta pro menu
    // A lista de apps mudou (app instalado/removido no PC). cur = onde o app da frente foi
    // parar na lista nova, ou -1 se ele saiu (aí volta pro primeiro, com o menu fechado).
    void set_apps(uint8_t count, int cur);

    bool is_open() const { return open_; }
    uint8_t current() const { return cur_; }
    uint8_t previous() const { return prev_; }
    uint8_t count() const { return count_; }

    // Posição x do ícone do app `app` no quadro de agora (center_x = onde ele fica parado).
    // Devolve false se ele não aparece. Trocando de app: o antigo sai pela esquerda e o
    // novo entra pela direita; voltando de um app: o ícone dele entra pela esquerda.
    bool icon_x(uint8_t app, uint32_t now_ms, int center_x, int& x) const;

private:
    uint8_t count_;
    uint8_t cur_ = 0;
    uint8_t prev_ = 0;
    bool open_ = false;
    bool returning_ = false;
    bool sliding_ = false;  // ainda não mudou nada: sem animação
    uint32_t changed_ms_ = 0;
};
