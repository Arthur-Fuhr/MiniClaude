#include "game.h"

void Game::reset(uint32_t seed) {
    state_ = State::Ready;
    y_ = vy_ = dist_ = 0;
    speed_ = SPEED0;
    spawn_in_ = 120;  // primeiro obstáculo nasce depois de um respiro
    over_ms_ = 0;
    rng_ = seed ? seed : 1;
    n_ = 0;
}

uint32_t Game::rand_() {  // xorshift32: barato e suficiente pra sortear obstáculos
    rng_ ^= rng_ << 13;
    rng_ ^= rng_ >> 17;
    rng_ ^= rng_ << 5;
    return rng_;
}

void Game::press() {
    if (state_ == State::Over) {
        if (over_ms_ < RESTART_MS) return;  // clique de nervoso logo depois de bater: ignora
        uint32_t seed = rand_();
        reset(seed);
        state_ = State::Running;
        return;
    }
    if (state_ == State::Ready) state_ = State::Running;
    if (on_ground()) vy_ = JUMP_V;
}

void Game::add_obstacle(float x, uint8_t w, uint8_t h, Kind k) {
    if (n_ < MAX_OBS) obs_[n_++] = {x, w, h, k};
}

bool Game::hits(const Obstacle& o) const {
    bool x_overlap = o.x < HIT_X1 && o.x + o.w > HIT_X0;
    return x_overlap && y_ < o.h;  // pés abaixo do topo do obstáculo
}

void Game::step(uint32_t dt_ms) {
    if (state_ == State::Over) {
        over_ms_ += dt_ms;
        return;
    }
    if (state_ != State::Running) return;
    while (dt_ms > 0) {  // passos de até 10 ms: o pulo não "atravessa" obstáculo
        float dt = (float)(dt_ms > 10 ? 10 : dt_ms);
        dt_ms -= (uint32_t)dt;

        // pulo: sobe, a gravidade puxa de volta
        if (!on_ground() || vy_ > 0) {
            y_ += vy_ * dt - GRAVITY * dt * dt / 2;
            vy_ -= GRAVITY * dt;
            if (y_ <= 0) y_ = vy_ = 0;
        }

        // mundo anda pra esquerda e acelera devagar
        float dx = speed_ * dt;
        dist_ += dx;
        speed_ = SPEED0 + dist_ * 0.000008f;
        if (speed_ > SPEED_MAX) speed_ = SPEED_MAX;
        for (uint8_t i = 0; i < n_;) {
            obs_[i].x -= dx;
            if (obs_[i].x + obs_[i].w < 0) {  // saiu da tela
                for (uint8_t j = i; j + 1 < n_; j++) obs_[j] = obs_[j + 1];
                n_--;
            } else {
                i++;
            }
        }

        // novo obstáculo: espaço mínimo = dá pra aterrissar e pular de novo
        spawn_in_ -= dx;
        if (spawn_in_ <= 0) {
            uint32_t r = rand_();
            switch (r % 3) {
                case 0: add_obstacle(128, 8, 6, Kind::Bug); break;    // um bug
                case 1: add_obstacle(128, 16, 6, Kind::Bug); break;   // dois bugs
                default: add_obstacle(128, 6, 10, Kind::Erro); break; // bloco "!"
            }
            float min_gap = 500.0f * speed_ + 24.0f;
            spawn_in_ = min_gap + (float)((r >> 8) % 90);
        }

        for (uint8_t i = 0; i < n_; i++) {
            if (hits(obs_[i])) {
                state_ = State::Over;
                over_ms_ = 0;
                return;
            }
        }
    }
}
