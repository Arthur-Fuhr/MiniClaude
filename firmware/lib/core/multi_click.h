#pragma once
#include <cstdint>

// Conta cliques seguidos: cada clique abre uma janela de WINDOW_MS; quando ela fecha sem
// clique novo, update() entrega quantos foram. No MAX-ésimo entrega na hora (click()).
// Segurar não passa por aqui: quem usa chama reset() e trata o segurar como sempre.
// (Mesma classe do app Música; usada também pelo app Discord.)
class MultiClick {
public:
    static constexpr uint32_t WINDOW_MS = 350;
    static constexpr uint8_t MAX = 3;

    uint8_t click(uint32_t now_ms);   // MAX se chegou no último, senão 0
    uint8_t update(uint32_t now_ms);  // quantos cliques, quando a janela fecha; senão 0
    void reset() { count_ = 0; }
    bool pending() const { return count_ > 0; }

private:
    uint8_t count_ = 0;
    uint32_t last_ms_ = 0;
};
