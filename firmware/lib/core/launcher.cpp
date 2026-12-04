#include "launcher.h"

#include "anim.h"

void AppLauncher::click(uint32_t now_ms) {
    if (open_ || count_ < 2) return;
    prev_ = cur_;
    cur_ = (uint8_t)((cur_ + 1) % count_);
    returning_ = false;
    sliding_ = true;
    changed_ms_ = now_ms;
}

void AppLauncher::hold(uint32_t now_ms) {
    (void)now_ms;
    if (count_ > 0) open_ = true;
}

void AppLauncher::close(uint32_t now_ms) {
    if (!open_) return;
    open_ = false;
    prev_ = cur_;
    returning_ = true;
    sliding_ = true;
    changed_ms_ = now_ms;
}

void AppLauncher::set_apps(uint8_t count, int cur) {
    count_ = count;
    if (cur < 0 || cur >= count) {
        cur_ = 0;
        open_ = false;
    } else {
        cur_ = (uint8_t)cur;
    }
    prev_ = cur_;
    sliding_ = false;
}

bool AppLauncher::icon_x(uint8_t app, uint32_t now_ms, int center_x, int& x) const {
    int off = sliding_ ? slide_offset(now_ms, changed_ms_, SLIDE_MS) : 0;  // 128 → 0
    if (app == cur_) {
        x = center_x + (returning_ ? -off : off);
        return true;
    }
    if (off > 0 && !returning_ && app == prev_) {
        x = center_x + off - 128;
        return true;
    }
    return false;
}
