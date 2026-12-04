import pytest

from miniclaude.plugins import cs2_paths


@pytest.fixture(autouse=True)
def _isolated(tmp_path_factory, monkeypatch):
    """Nenhum teste mexe na configuração de verdade nem no CS2 instalado no PC."""
    monkeypatch.setenv("MINICLAUDE_HOME", str(tmp_path_factory.mktemp("mc-home")))
    monkeypatch.setattr(cs2_paths, "steam_path", lambda: None)
