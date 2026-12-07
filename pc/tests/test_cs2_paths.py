from pathlib import Path

from miniclaude.plugins import cs2_paths
from miniclaude.plugins.cs2_paths import CFG_NAME, find_cfg_dir, library_paths, remove_cfg, write_cfg

VDF = r'''
"libraryfolders"
{
	"0"
	{
		"path"		"C:\\Program Files (x86)\\Steam"
		"apps"
		{
			"228980"		"123"
		}
	}
	"1"
	{
		"path"		"D:\\Jogos\\SteamLibrary"
		"apps"
		{
			"730"		"71765783987"
		}
	}
}
'''


def test_library_paths_reads_paths_and_apps():
    libs = library_paths(VDF)
    assert libs[0] == (Path(r"C:\Program Files (x86)\Steam"), {"228980"})
    assert libs[1] == (Path(r"D:\Jogos\SteamLibrary"), {"730"})


def _fake_steam(tmp_path, cs2_in_second=True):
    steam = tmp_path / "Steam"
    lib2 = tmp_path / "Lib2"
    (steam / "steamapps").mkdir(parents=True)
    vdf = VDF.replace(r"C:\\Program Files (x86)\\Steam", str(steam).replace("\\", "\\\\"))
    vdf = vdf.replace(r"D:\\Jogos\\SteamLibrary", str(lib2).replace("\\", "\\\\"))
    (steam / "steamapps" / "libraryfolders.vdf").write_text(vdf, encoding="utf-8")
    cfg = lib2 / "steamapps" / "common" / "Counter-Strike Global Offensive" / "game" / "csgo" / "cfg"
    cfg.mkdir(parents=True)
    return steam, cfg


def test_find_cfg_dir_uses_library_with_730(tmp_path):
    steam, cfg = _fake_steam(tmp_path)
    assert find_cfg_dir(steam) == cfg


def test_find_cfg_dir_none_without_steam(tmp_path, monkeypatch):
    monkeypatch.setattr(cs2_paths, "steam_path", lambda: None)
    assert find_cfg_dir() is None
    assert find_cfg_dir(tmp_path / "nao-existe") is None


def test_find_cfg_dir_none_when_folder_missing(tmp_path):
    steam, cfg = _fake_steam(tmp_path)
    cfg.rmdir()
    assert find_cfg_dir(steam) is None


def test_write_cfg_contents(tmp_path):
    p = write_cfg(tmp_path, "tok123")
    assert p == tmp_path / CFG_NAME
    text = p.read_text(encoding="utf-8")
    assert '"uri" "http://127.0.0.1:47778"' in text
    assert '"token" "tok123"' in text
    assert '"round" "1"' in text
    assert '"player_state" "1"' in text


def test_remove_cfg_only_removes_ours(tmp_path):
    other = tmp_path / "gamestate_integration_logitech.cfg"
    other.write_text("x")
    write_cfg(tmp_path, "t")
    assert remove_cfg(tmp_path) is True
    assert not (tmp_path / CFG_NAME).exists()
    assert other.exists()
    assert remove_cfg(tmp_path) is False


def test_linux_steam_path_finds_flatpak(tmp_path):
    assert cs2_paths.linux_steam_path(tmp_path) is None
    steam = tmp_path / ".var/app/com.valvesoftware.Steam/.local/share/Steam"
    (steam / "steamapps").mkdir(parents=True)
    assert cs2_paths.linux_steam_path(tmp_path) == steam.resolve()
