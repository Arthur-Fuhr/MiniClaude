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
        a.at_ms = now_ms;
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
    } else if (!strcmp(t, "apps")) {
        apps_on = 0;
        for (const char* id : doc["on"].as<JsonArray>()) {
            if (id && !strcmp(id, "cs2")) apps_on |= APP_BIT_CS2;
            if (id && !strcmp(id, "music")) apps_on |= APP_BIT_MUSIC;
            if (id && !strcmp(id, "discord")) apps_on |= APP_BIT_DISCORD;
            if (id && !strcmp(id, "monitor")) apps_on |= APP_BIT_MONITOR;
            if (id && !strcmp(id, "teams")) apps_on |= APP_BIT_TEAMS;
            if (id && !strcmp(id, "weather")) apps_on |= APP_BIT_WEATHER;
            if (id && !strcmp(id, "homeassistant")) apps_on |= APP_BIT_HOME;
        }
    } else if (!strcmp(t, "cs2")) {
        auto ch = [&](const char* key, char def) {
            const char* v = doc[key] | "";
            return v[0] ? v[0] : def;
        };
        auto u8 = [&](const char* key, int hi) {
            int v = doc[key] | 0;
            return (uint8_t)(v < 0 ? 0 : v > hi ? hi : v);
        };
        int32_t left = doc["left"].isNull() ? -1 : doc["left"].as<int32_t>();
        int32_t rt = doc["rt"].isNull() ? -1 : doc["rt"].as<int32_t>();
        cs2.apply(ch("ph", '-'), u8("hp", 100), u8("ar", 100), doc["hm"] | false,
                  doc["$"] | (int32_t)0, u8("k", 10), u8("hs", 10), u8("fl", 255), u8("bn", 255),
                  u8("ct", 99), u8("tt", 99), ch("tm", '-'), ch("b", '-'), left, now_ms, rt,
                  doc["rx"] | false);
    } else if (!strcmp(t, "music")) {
        const char* ti = doc["ti"].is<const char*>() ? doc["ti"].as<const char*>() : nullptr;
        music.apply(ti, doc["ar"] | "", doc["p"] | false, doc["pos"] | 0, doc["dur"] | 0, now_ms);
    } else if (!strcmp(t, "dc")) {
        const char* us[Discord::MAX_USERS];
        uint8_t n = 0;
        for (const char* u : doc["us"].as<JsonArray>()) {
            if (n == Discord::MAX_USERS) break;
            us[n++] = u ? u : "?";
        }
        int sp = doc["sp"] | 0, total = doc["n"] | 0;
        dc.apply(doc["st"] | "off", doc["ch"].is<const char*>() ? doc["ch"].as<const char*>() : nullptr,
                 doc["mu"] | false, doc["de"] | false, us, n, (uint8_t)(sp < 0 ? 0 : sp > 255 ? 255 : sp),
                 (uint16_t)(total < 0 ? 0 : total > 999 ? 999 : total), now_ms);
    } else if (!strcmp(t, "tm")) {
        const char* pr = doc["pr"] | "O";
        const char* mt = doc["mt"].is<const char*>() ? doc["mt"].as<const char*>() : nullptr;
        int mu = doc["mu"].is<int>() ? doc["mu"].as<int>() : -1;
        tm.apply(doc["st"] | "off", doc["cd"] | "", pr[0], doc["un"] | 0, mt, doc["mi"] | 0,
                 (doc["on"] | 0) != 0, mu, now_ms);
    } else if (!strcmp(t, "perm")) {
        uint16_t id = (uint16_t)(doc["id"] | 0);
        if (doc["end"] | 0) {
            if (perm.id == id) perm.active = false;  // o PC desistiu de esperar
        } else {
            perm.active = true;
            perm.id = id;
            copy_str(perm.tool, sizeof perm.tool, doc["tool"] | "?");
            copy_str(perm.txt, sizeof perm.txt, doc["txt"] | "");
            copy_str(perm.q, sizeof perm.q, doc["q"] | "Pode continuar?");
            int s = doc["s"] | 25;
            perm.secs = (uint32_t)(s < 1 ? 1 : s > 120 ? 120 : s);
            perm.start_ms = now_ms;
        }
    } else if (!strcmp(t, "ask")) {
        uint16_t id = (uint16_t)(doc["id"] | 0);
        if (doc["end"] | 0) {
            if (ask.id == id) ask.active = false;
        } else {
            ask = Ask();
            ask.active = true;
            ask.id = id;
            ask.i = (uint8_t)(doc["i"] | 1);
            ask.n = (uint8_t)(doc["n"] | 1);
            copy_str(ask.q, sizeof ask.q, doc["q"] | "");
            copy_str(ask.h, sizeof ask.h, doc["h"] | "");
            ask.multi = (doc["m"] | 0) != 0;
            for (const char* o : doc["o"].as<JsonArray>()) {
                if (ask.nopt == Ask::MAX_OPTS) break;
                copy_str(ask.opts[ask.nopt++], sizeof ask.opts[0], o ? o : "?");
            }
            int s = doc["s"] | 90;
            ask.secs = (uint32_t)(s < 1 ? 1 : s > 300 ? 300 : s);
            ask.start_ms = now_ms;
            if (ask.nopt == 0) ask.active = false;
        }
    } else if (!strcmp(t, "ha")) {
        home.begin(doc["st"] | "off", now_ms);
        for (JsonArray it : doc["it"].as<JsonArray>()) {
            const char* k = it[1] | "S";
            home.add(it[0] | "?", k[0], it[2] | "", now_ms);
        }
    } else if (!strcmp(t, "wx")) {
        const char* ic = doc["ic"] | "N";
        bool hilo = doc["hi"].is<int>() && doc["lo"].is<int>();
        int rain = doc["pp"].is<int>() ? doc["pp"].as<int>() : -1;
        wx.apply(doc["c"] | "", doc["tp"] | 0, doc["fl"] | (doc["tp"] | 0), ic[0],
                 (doc["dy"] | 1) != 0, hilo, doc["hi"] | 0, doc["lo"] | 0, rain, now_ms);
        for (JsonArray h : doc["h"].as<JsonArray>()) {
            const char* hic = h[2] | "N";
            wx.add_hour(h[0] | 0, h[1] | 0, hic[0]);
        }
    } else if (!strcmp(t, "mon")) {
        auto num = [&](const char* key) -> int32_t {
            return doc[key].is<int32_t>() ? doc[key].as<int32_t>() : -1;
        };
        auto i16 = [&](const char* key) -> int16_t {
            int32_t v = num(key);
            return (int16_t)(v < -1 ? -1 : v > 30000 ? 30000 : v);
        };
        mon.apply(i16("c"), i16("r"), i16("g"), i16("ct"), i16("gt"), i16("ru"), i16("rt"),
                  num("vu"), num("vt"), i16("gp"), i16("gc"), i16("gf"), doc["gn"] | "", now_ms);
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

uint8_t DeviceState::expire_alerts(uint32_t now_ms) {
    uint8_t n = 0;
    while (qlen && now_ms - queue[0].at_ms >= ALERT_MAX_MS) {
        remove_at(0);
        n++;
    }
    return n;
}

void DeviceState::ack() {
    if (qlen) remove_at(0);
}

const Alert* DeviceState::current() const {
    return qlen ? &queue[0] : nullptr;
}
