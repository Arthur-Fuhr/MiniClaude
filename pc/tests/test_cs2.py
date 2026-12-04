import json
import urllib.error
import urllib.request

from miniclaude.plugins.cs2 import BOMB_MS, STALE_S, Cs2State, start_gsi_server
from miniclaude.protocol import apps_msg

ME = "76561190000000001"


def payload(**over):
    p = {
        "provider": {"name": "Counter-Strike 2", "appid": 730, "steamid": ME},
        "map": {"name": "de_dust2", "phase": "live", "round": 4,
                "team_ct": {"score": 3}, "team_t": {"score": 1}},
        "round": {"phase": "live"},
        "player": {"steamid": ME, "team": "CT", "activity": "playing",
                   "state": {"health": 87, "armor": 100, "helmet": True, "flashed": 0,
                             "smoked": 0, "burning": 0, "money": 2350, "round_kills": 2,
                             "round_killhs": 1, "equip_value": 4700}},
    }
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    return p


def msg(st, now):
    m = st.message(now)
    return None if m is None else json.loads(m)


def test_basic_fields():
    st = Cs2State()
    st.update(payload(), 100.0)
    d = msg(st, 100.0)
    assert d["t"] == "cs2"
    assert (d["ph"], d["hp"], d["ar"], d["hm"], d["$"], d["k"], d["hs"]) == ("l", 87, 100, True, 2350, 2, 1)
    assert (d["ct"], d["tt"], d["tm"], d["b"]) == (3, 1, "C", "-")
    assert "left" not in d


def test_freezetime_and_warmup_phases():
    st = Cs2State()
    st.update(payload(round={"phase": "freezetime"}), 1.0)
    assert msg(st, 1.0)["ph"] == "f"
    st.update(payload(map={"phase": "warmup", "team_ct": {"score": 0}, "team_t": {"score": 0}},
                      round=None), 2.0)
    assert msg(st, 2.0)["ph"] == "w"


def test_bomb_planted_counts_from_plant():
    st = Cs2State()
    st.update(payload(), 10.0)
    st.update(payload(round={"phase": "live", "bomb": "planted"}), 11.0)
    d = msg(st, 11.0)
    assert d["b"] == "p" and d["left"] == BOMB_MS
    st.update(payload(round={"phase": "live", "bomb": "planted"}), 15.0)  # repetição
    assert msg(st, 15.5)["left"] == BOMB_MS - 4500


def test_bomb_defused_and_exploded():
    st = Cs2State()
    st.update(payload(round={"phase": "live", "bomb": "planted"}), 1.0)
    st.update(payload(round={"phase": "over", "bomb": "defused"}), 20.0)
    assert msg(st, 20.0)["b"] == "d"
    st.update(payload(round={"phase": "live", "bomb": "planted"}), 30.0)
    st.update(payload(round={"phase": "over", "bomb": "exploded"}), 70.0)
    assert msg(st, 70.0)["b"] == "e"


def test_no_round_clears_bomb():
    st = Cs2State()
    st.update(payload(round={"phase": "live", "bomb": "planted"}), 1.0)
    st.update(payload(round=None), 5.0)
    d = msg(st, 5.0)
    assert d["b"] == "-" and d["ph"] == "-"


def test_spectated_player_ignored_round_kept():
    st = Cs2State()
    st.update(payload(), 1.0)
    other = payload(round={"phase": "live", "bomb": "planted"})
    other["player"] = dict(other["player"], steamid="76561190000000099",
                           state=dict(other["player"]["state"], health=100, money=9000))
    st.update(other, 2.0)
    d = msg(st, 2.0)
    assert d["hp"] == 0          # eu morri: estou assistindo outro
    assert d["$"] == 2350        # dinheiro é o meu, não o do outro
    assert d["b"] == "p"         # a bomba do round vale


def test_changed_flag():
    st = Cs2State()
    st.update(payload(), 1.0)
    assert st.take_changed() is True
    st.update(payload(), 2.0)
    assert st.take_changed() is False
    p = payload()
    p["player"]["state"]["health"] = 40
    st.update(p, 3.0)
    assert st.take_changed() is True


def test_stale_returns_none():
    st = Cs2State()
    assert st.message(0.0) is None
    st.update(payload(), 1.0)
    assert st.message(1.0 + STALE_S + 1) is None


def test_flash_clamped():
    st = Cs2State()
    p = payload()
    p["player"]["state"]["flashed"] = 300
    st.update(p, 1.0)
    assert msg(st, 1.0)["fl"] == 255


def test_apps_msg():
    assert json.loads(apps_msg(["cs2"])) == {"t": "apps", "on": ["cs2"]}


def _post(port, body):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=2).status


def test_server_checks_token():
    got = []
    srv = start_gsi_server(got.append, "segredo", port=0)
    port = srv.server_address[1]
    try:
        try:
            _post(port, dict(payload(), auth={"token": "errado"}))
            raise AssertionError("devia recusar")
        except urllib.error.HTTPError as e:
            assert e.code == 403
        assert _post(port, dict(payload(), auth={"token": "segredo"})) == 200
        assert len(got) == 1 and got[0]["map"]["name"] == "de_dust2"
    finally:
        srv.shutdown()


def test_round_time_estimated_from_mode():
    st = Cs2State()
    p = payload(round={"phase": "freezetime"})
    p["map"]["mode"] = "competitive"
    st.update(p, 10.0)
    d = msg(st, 12.0)
    assert d["rt"] == 18000 and "rx" not in d
    p = payload(round={"phase": "live"})
    p["map"]["mode"] = "competitive"
    st.update(p, 30.0)
    assert msg(st, 31.0)["rt"] == 114000


def test_round_time_unknown_mode_or_mid_phase():
    st = Cs2State()
    st.update(payload(round={"phase": "live"}), 1.0)  # modo desconhecido
    assert "rt" not in msg(st, 1.0)


def test_round_time_exact_from_phase_countdowns():
    st = Cs2State()
    st.update(payload(phase_countdowns={"phase": "live", "phase_ends_in": "83.4"}), 5.0)
    d = msg(st, 6.0)
    assert d["rt"] == 82400 and d["rx"] is True


def test_bomb_exact_from_phase_countdowns():
    st = Cs2State()
    st.update(payload(round={"phase": "live", "bomb": "planted"},
                      phase_countdowns={"phase": "bomb", "phase_ends_in": "38.5"}), 10.0)
    d = msg(st, 10.0)
    assert d["left"] == 38500 and "rt" not in d


def test_update_sets_changed_event():
    st = Cs2State()
    assert not st.changed.is_set()
    st.update(payload(), 1.0)
    assert st.changed.is_set()
