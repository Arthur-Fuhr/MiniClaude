"""miniclaude plugin list | install <id> | uninstall <id> (o instalador usa o install)."""
from __future__ import annotations

from . import plugins
from .config import load_config, save_config


def main(argv: list[str]) -> int:
    import sys
    for stream in (sys.stdout, sys.stderr):  # console do Windows (cp1252) não tem "✓"
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    cfg = load_config()
    if not argv or argv[0] == "list":
        for p in plugins.PLUGINS:
            ok, text = plugins.status(cfg, p.id)
            print(f"{p.id:8} {'[x]' if ok else '[ ]'} {p.name} - {text}")
        return 0
    if len(argv) != 2 or argv[0] not in ("install", "uninstall") or not plugins.find(argv[1]):
        print("uso: miniclaude plugin list | install <id> | uninstall <id>")
        print("ids: " + ", ".join(p.id for p in plugins.PLUGINS))
        return 2
    action, pid = argv
    try:
        if action == "install":
            print(plugins.install(cfg, pid))
        else:
            print(plugins.uninstall(cfg, pid))
        return 0
    except plugins.PluginError as e:
        print(e)
        return 1
    finally:
        save_config(None, cfg)  # mesmo sem achar o jogo, o app fica ligado
