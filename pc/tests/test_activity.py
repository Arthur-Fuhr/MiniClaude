import json

from miniclaude.activity import ActivityReader, describe_tool


def test_bash_uses_description():
    assert describe_tool("Bash", {"command": "pytest -q", "description": "Run suite"}) == "Run suite"


def test_bash_without_description():
    assert describe_tool("PowerShell", {"command": "Get-Process python"}) == "Rodando Get-Process p"


def test_edit_write_read_use_basename():
    assert describe_tool("Edit", {"file_path": r"C:\a\firmware\src\ui.cpp"}) == "Editando ui.cpp"
    assert describe_tool("Write", {"file_path": "/x/y/main.py"}) == "Editando main.py"
    assert describe_tool("Read", {"file_path": "/x/README.md"}) == "Lendo README.md"


def test_agent():
    assert describe_tool("Agent", {"description": "Final review"}) == "Ajudante: Final revie"


def test_unknown_and_mcp():
    assert describe_tool("mcp__ccd_turn__update_plan", {}) == "update_plan"
    assert describe_tool("WebSearch", {"query": "x"}) == "WebSearch"


def test_long_description_is_cut_and_ascii():
    out = describe_tool("Bash", {"description": "Instalar dependências do projeto inteiro"})
    assert out == "Instalar dependencias" and len(out) <= 21


def _line(name, inp):
    return json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "ok"}, {"type": "tool_use", "name": name, "input": inp}]}}) + "\n"


def test_reader_incremental(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(_line("Read", {"file_path": "/a/x.py"}), encoding="utf-8")
    r = ActivityReader()
    assert r.last(str(p)) == "Lendo x.py"
    data = p.read_bytes()
    p.write_bytes(data.replace(b"x.py", b"z.py"))  # quem relê do início veria z.py
    assert r.last(str(p)) == "Lendo x.py"
    with p.open("a", encoding="utf-8") as f:
        f.write(_line("Edit", {"file_path": "/a/ui.cpp"}))
    assert r.last(str(p)) == "Editando ui.cpp"


def test_reader_missing_file():
    assert ActivityReader().last("/nao/existe.jsonl") is None
    assert ActivityReader().last(None) is None


def test_first_read_only_looks_at_the_tail(tmp_path):
    p = tmp_path / "s.jsonl"
    filler = json.dumps({"type": "user", "message": {"content": "x" * 200}}) + "\n"
    p.write_text(_line("Read", {"file_path": "/a/antigo.py"}) + filler * 20 + _line("Edit", {"file_path": "/a/novo.py"}),
                 encoding="utf-8")
    r = ActivityReader(tail=1000)
    assert r.last(str(p)) == "Editando novo.py"
    r2 = ActivityReader(tail=1000)
    p.write_text(_line("Read", {"file_path": "/a/antigo.py"}) + filler * 20, encoding="utf-8")
    assert r2.last(str(p)) is None                   # a ação antiga ficou fora da janela


def test_forget_ignores_previous_turn(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(_line("Edit", {"file_path": "/a/ui.cpp"}), encoding="utf-8")
    r = ActivityReader()
    assert r.last(str(p)) == "Editando ui.cpp"
    r.forget(str(p))                                 # nova mensagem do usuário
    assert r.last(str(p)) is None
    with p.open("a", encoding="utf-8") as f:
        f.write(_line("Read", {"file_path": "/a/x.md"}))
    assert r.last(str(p)) == "Lendo x.md"
