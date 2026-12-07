# Lê ../VERSION e passa pro firmware como FW_VERSION (a mesma versão do programa do PC).
Import("env")  # noqa: F821
from pathlib import Path

version = (Path(env.subst("$PROJECT_DIR")).parent / "VERSION").read_text().strip()  # noqa: F821
env.Append(CPPDEFINES=[("FW_VERSION", env.StringifyMacro(version))])  # noqa: F821
