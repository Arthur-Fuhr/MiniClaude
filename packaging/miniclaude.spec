# PyInstaller: dois exes na mesma pasta (onedir).
#   MiniClaude.exe       -> bandeja (sem console)
#   miniclaude-hook.exe  -> gancho do Claude Code (console, precisa de stdin)
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

HERE = os.path.dirname(os.path.abspath(SPEC))
PC = os.path.join(HERE, "..", "pc")

tray = Analysis([os.path.join(HERE, "entry_tray.py")], pathex=[PC],
                hiddenimports=["pystray._win32", "miniclaude.tray", "miniclaude.setup_actions",
                               "miniclaude.fake_sender", "miniclaude.install_hooks", "miniclaude.daemon",
                               "miniclaude.plugin_cli", "miniclaude.plugins_window",
                               "miniclaude.plugins.cs2", "miniclaude.plugins.music",
                               "miniclaude.plugins.discord", "miniclaude.plugins.teams",
                               "miniclaude.plugins.weather", "miniclaude.plugins.homeassistant",
                               "miniclaude.updater",
                               "miniclaude.permission",
                               "miniclaude.plugins.monitor", "psutil", "pynvml",
                               "winrt.windows.media.control", "winrt.windows.foundation",
                               "winrt.windows.foundation.collections", "winrt.system",
                               *collect_submodules("esptool")],
                # o esptool precisa dos "stubs" (json) pra gravar o firmware do aparelho
                datas=collect_data_files("esptool"))
hook = Analysis([os.path.join(HERE, "entry_hook.py")], pathex=[PC],
                excludes=["tkinter", "PIL", "pystray", "serial"])

tray_pyz = PYZ(tray.pure)
hook_pyz = PYZ(hook.pure)

tray_exe = EXE(tray_pyz, tray.scripts, [], exclude_binaries=True, name="MiniClaude",
               console=False, icon=os.path.join(HERE, "miniclaude.ico"))
hook_exe = EXE(hook_pyz, hook.scripts, [], exclude_binaries=True, name="miniclaude-hook",
               console=True)

coll = COLLECT(tray_exe, tray.binaries, tray.datas,
               hook_exe, hook.binaries, hook.datas,
               name="MiniClaude")
