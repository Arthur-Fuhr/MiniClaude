from datetime import datetime, timedelta, timezone

from miniclaude.pace import PaceTracker
from miniclaude.usage_api import Limits, parse_usage

BRT = timezone(timedelta(hours=-3))
T0 = datetime(2026, 12, 4, 14, 0, tzinfo=BRT).timestamp()   # 14:00 local
RESET_5H = T0 + 4 * 3600                                    # 18:00
WK_RESET = datetime(2026, 12, 11, 0, 0, tzinfo=BRT).timestamp()  # sexta 00h


def lim(h5, wk=18):
    return Limits(h5=round(h5), wk=wk, reset_5h_s=None, h5_precise=h5,
                  reset_5h_at=RESET_5H, wk_reset_at=WK_RESET)


def test_parse_usage_reads_precise_and_reset_epochs():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    p = {"five_hour": {"utilization": 22.0, "utilization_precise": 21.1, "resets_at": "2026-12-04T13:00:00+00:00"},
         "seven_day": {"utilization": 18.0, "resets_at": "2026-12-11T03:00:00+00:00"}}
    l = parse_usage(p, now)
    assert l.h5 == 22 and l.h5_precise == 21.1 and l.reset_5h_s == 3600
    assert l.reset_5h_at == datetime(2026, 12, 4, 13, tzinfo=timezone.utc).timestamp()
    assert l.wk_reset_at == datetime(2026, 12, 11, 3, tzinfo=timezone.utc).timestamp()


def test_calculating_without_enough_data():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(20))
    assert p.lines(T0, lim(20)) == ("5h: 20%", "calculando...", "Semana 18% sex 00h")


def test_projection_hits_before_reset():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(20))
    p.add(T0 + 600, lim(25))            # +5% em 10 min = +30%/h
    l1, l2, _ = p.lines(T0 + 600, lim(25))
    assert l1 == "5h: 25% (+30%/h)"
    assert l2 == "Bate 100% as 16:40"     # 75% / 30%/h = 2h30 depois de 14:10


def test_projection_after_reset_does_not_hit():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(20))
    p.add(T0 + 1800, lim(21))           # +2%/h
    assert p.lines(T0 + 1800, lim(21))[1] == "Nao bate ate o reset"


def test_flat_or_negative_rate_does_not_hit():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(30))
    p.add(T0 + 900, lim(30))
    assert p.lines(T0 + 900, lim(30))[1] == "Nao bate ate o reset"


def test_old_samples_dropped_and_reset_change_clears():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(10))
    p.add(T0 + 2400, lim(50))           # amostra de T0 já tem > 30 min
    assert p.lines(T0 + 2400, lim(50))[1] == "calculando..."
    new = Limits(h5=1, wk=18, reset_5h_s=None, h5_precise=1.0, reset_5h_at=RESET_5H + 5 * 3600, wk_reset_at=WK_RESET)
    p.add(T0 + 2500, lim(51))
    p.add(T0 + 2600, new)               # janela de 5h virou: começa do zero
    assert p.lines(T0 + 2600, new)[1] == "calculando..."


def test_without_limits():
    p = PaceTracker(tz=BRT)
    assert p.lines(T0, None) == ("5h: --%", "sem dados do Claude", "Semana --%")
    assert p.lines(T0, None, no_login=True) == ("5h: --%", "sem login do Claude", "Semana --%")


def test_reset_jitter_does_not_clear_samples():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(20))
    jitter = Limits(h5=25, wk=18, reset_5h_s=None, h5_precise=25.0, reset_5h_at=RESET_5H + 0.4, wk_reset_at=WK_RESET)
    p.add(T0 + 600, jitter)
    assert p.lines(T0 + 600, jitter)[1] == "Bate 100% as 16:40"


def test_tiny_rate_without_reset_does_not_crash():
    p = PaceTracker(tz=BRT)
    a = Limits(h5=1, wk=1, reset_5h_s=None, h5_precise=1.0, reset_5h_at=None, wk_reset_at=None)
    b = Limits(h5=1, wk=1, reset_5h_s=None, h5_precise=1.0000000001, reset_5h_at=None, wk_reset_at=None)
    p.add(T0, a)
    p.add(T0 + 600, b)
    assert p.lines(T0 + 600, b)[1] == "Nao bate ate o reset"


def test_warn_only_when_hit_is_close():
    p = PaceTracker(tz=BRT)
    p.add(T0, lim(80))
    p.add(T0 + 600, lim(90))            # +60%/h → bate em 10 min
    assert p.warn(T0 + 600, lim(90)) is True
    q = PaceTracker(tz=BRT)
    q.add(T0, lim(20))
    q.add(T0 + 600, lim(25))            # bate em 2h30
    assert q.warn(T0 + 600, lim(25)) is False
    assert PaceTracker(tz=BRT).warn(T0, None) is False
