"""Quando perguntar "Conectar à sua conta do Claude?" e o que guardar da resposta."""
from __future__ import annotations


def should_ask(cfg: dict, connected: bool) -> bool:
    return connected and not cfg.get("account_asked", False)


def apply_answer(cfg: dict, connect: bool) -> dict:
    cfg["account_asked"] = True
    cfg["account_connected"] = connect
    return cfg
