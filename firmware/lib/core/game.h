#pragma once
#include <cstdint>

// Joguinho do pulo (Configurações → Extras): o bonequinho do MiniClaude corre sozinho
// e pula "bugs" (besourinhos de código) e blocos de erro "!". 1 clique = pula.
// Coordenadas da tela: x cresce pra direita; alturas medidas do chão pra cima.
class Game {
public:
    enum class State : uint8_t { Ready, Running, Over };
    enum class Kind : uint8_t { Bug, Erro };

    static constexpr int PLAYER_X = 10;    // canto esquerdo do bonequinho
    static constexpr int HIT_X0 = 14;      // caixa de colisão (menor que o desenho, mais justo)
    static constexpr int HIT_X1 = 26;
    static constexpr int HIT_H = 13;
    static constexpr float JUMP_V = 0.25f;     // px/ms pra cima
    static constexpr float GRAVITY = 0.001f;   // px/ms²  → pulo de ~31 px
    static constexpr float SPEED0 = 0.08f;     // px/ms no começo
    static constexpr float SPEED_MAX = 0.16f;
    static constexpr uint8_t MAX_OBS = 4;
    static constexpr uint32_t RESTART_MS = 600;  // depois de perder, espera antes de aceitar clique

    struct Obstacle {
        float x;
        uint8_t w, h;
        Kind kind;
    };

    void reset(uint32_t seed);
    // Clique: Ready começa (e já pula); Running pula se está no chão; Over recomeça.
    void press();
    // Avança dt_ms (chamado a cada quadro). Bateu = vira Over.
    void step(uint32_t dt_ms);

    State state() const { return state_; }
    float height() const { return y_; }  // altura dos pés acima do chão
    bool on_ground() const { return y_ <= 0.0f; }
    float distance() const { return dist_; }  // px andados (chão rolando)
    uint32_t score() const { return (uint32_t)(dist_ / 10.0f); }
    float speed() const { return speed_; }
    uint8_t obstacle_count() const { return n_; }
    const Obstacle& obstacle(uint8_t i) const { return obs_[i]; }
    // Teste/depuração: põe um obstáculo na posição x.
    void add_obstacle(float x, uint8_t w, uint8_t h, Kind k);
    void set_spawn_in(float px) { spawn_in_ = px; }

private:
    bool hits(const Obstacle& o) const;
    uint32_t rand_();

    State state_ = State::Ready;
    float y_ = 0, vy_ = 0, speed_ = SPEED0, dist_ = 0, spawn_in_ = 0;
    uint32_t over_ms_ = 0;
    uint32_t rng_ = 1;
    Obstacle obs_[MAX_OBS] = {};
    uint8_t n_ = 0;
};
