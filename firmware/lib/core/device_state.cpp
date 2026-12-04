#include "device_state.h"

#include <ArduinoJson.h>
#include <cstring>

static void copy_str(char* dst, size_t cap, const char* src) {
    strncpy(dst, src ? src : "", cap - 1);
    dst[cap - 1] = '\0';
}

void DeviceState::remove_at(uint8_t i) {
    for (uint8_t j = i; j + 1 < qlen; j++) queue[j] = queue[j + 1];
    qlen--;
}

bool DeviceState::apply(const char* json_line, uint32_t now_ms) {
    JsonDocument doc;
    if (deserializeJson(doc, json_line)) return false;
    const char* t = doc["t"];
    if (!t) return false;

    if (!strcmp(t, "usage")) {
        h5 = doc["h5"].isNull() ? -1 : doc["h5"].as<int16_t>();
        wk = doc["wk"].isNull() ? -1 : doc["wk"].as<int16_t>();
        tok = doc["tok"] | (uint64_t)0;
        rst = doc["rst"].isNull() ? -1 : doc["rst"].as<int32_t>();
        no_login = doc["nl"] | false;
    } else if (!strcmp(t, "alert")) {
        Alert a{};
        const char* kind = doc["kind"] | "done";
        a.kind = !strcmp(kind, "waiting") ? 'w' : 'd';
        copy_str(a.proj, sizeof a.proj, doc["proj"] | "?");
        copy_str(a.sid, sizeof a.sid, doc["sid"] | "");
        for (uint8_t i = 0; i < qlen; i++) {
            if (!strcmp(queue[i].sid, a.sid)) { remove_at(i); break; }
        }
        if (qlen == MAX_ALERTS) remove_at(0);
        queue[qlen++] = a;
    } else if (!strcmp(t, "clear")) {
        char sid[9];
        copy_str(sid, sizeof sid, doc["sid"] | "");
        for (uint8_t i = 0; i < qlen;) {
            if (!strcmp(queue[i].sid, sid)) remove_at(i); else i++;
        }
    } else if (!strcmp(t, "renew")) {
        renew_count++;
    } else if (!strcmp(t, "accts")) {
        nacct = 0;
        acct_active = -1;
        const char* a = doc["a"] | "";
        for (JsonObject it : doc["items"].as<JsonArray>()) {
            if (nacct == MAX_ACCT) break;
            Account& x = acct[nacct];
            copy_str(x.id, sizeof x.id, it["id"] | "");
            copy_str(x.n, sizeof x.n, it["n"] | "?");
            if (a[0] && !strcmp(x.id, a)) acct_active = (int8_t)nacct;
            nacct++;
        }
    } else if (!strcmp(t, "now")) {
        const char* st = doc["state"] | "idle";
        now_state = !strcmp(st, "working") ? 'w' : !strcmp(st, "waiting") ? 'a' : 'i';
        // campos da tela Agora são opcionais: o formato antigo mantém os textos
        if (doc["n"].is<const char*>()) copy_str(now_name, sizeof now_name, doc["n"]);
        if (doc["act"].is<const char*>()) copy_str(now_act, sizeof now_act, doc["act"]);
        if (!doc["since"].isNull()) now_since = doc["since"] | 0;
    } else if (!strcmp(t, "sessions")) {
        nsess = 0;
        for (JsonObject it : doc["items"].as<JsonArray>()) {
            if (nsess == MAX_SESS) break;
            Session& x = sess[nsess++];
            copy_str(x.n, sizeof x.n, it["n"] | "?");
            const char* st = it["s"] | "i";
            x.s = st[0] ? st[0] : 'i';
            x.ago = it["ago"] | 0;
        }
    } else if (!strcmp(t, "pace")) {
        copy_str(pace[0], LINE, doc["l1"] | "");
        copy_str(pace[1], LINE, doc["l2"] | "");
        copy_str(pace[2], LINE, doc["l3"] | "");
        pace_warn = doc["warn"] | false;
    } else if (!strcmp(t, "time")) {
        epoch_at_ms = doc["epoch"] | (int64_t)0;
        epoch_set_ms = now_ms;
        tz = doc["tz"] | 0;
    } else {
        return false;
    }
    last_msg_ms = now_ms;
    return true;
}

void DeviceState::ack() {
    if (qlen) remove_at(0);
}

const Alert* DeviceState::current() const {
    return qlen ? &queue[0] : nullptr;
}
