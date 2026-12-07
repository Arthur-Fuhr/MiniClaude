# Lançar uma versão do MiniClaude

Cada versão vira uma **release** no GitHub com três arquivos, montados sozinhos pelo GitHub
Actions (`.github/workflows/release.yml`):

| Arquivo | O que é |
|---|---|
| `miniclaude-firmware.bin` | Firmware completo do aparelho (gravado no endereço `0x0`) |
| `MiniClaude-linux.tar.gz` | Programa do PC pro Linux (instala com `packaging/linux/install.sh`) |
| `MiniClaude-Setup.exe` | Instalador do Windows |

Os PCs com o MiniClaude instalado baixam daí e se atualizam sozinhos (ver "Como a atualização
chega" abaixo).

## Passo a passo

Rode tudo **dentro da pasta do repositório** (fora dela o git responde
`fatal: not a git repository`).

1. **Escolha o número.** Use `MAIOR.MENOR.CORREÇÃO`:
   - correção pequena: `0.5.0` → `0.5.1`
   - função nova: `0.5.1` → `0.6.0`

2. **Troque a versão em dois lugares** (um teste confere que estão iguais):
   - arquivo `VERSION` na raiz
   - `__version__` em `pc/miniclaude/__init__.py`

   O firmware e o instalador do Windows leem o `VERSION` sozinhos.

3. **Confira os testes** (opcional, o Actions roda de novo):
   ```bash
   cd pc && .venv/bin/pytest -q && cd ../firmware && ../pc/.venv/bin/pio test -e native && cd ..
   ```

4. **Commit, tag e envio:**
   ```bash
   cd ~/Documentos/GitHub/MiniClaude
   git commit -am "chore: versao 0.6.0"
   git tag v0.6.0
   git push origin main v0.6.0
   ```
   A tag tem que ser `v` + o número do `VERSION`; se não bater, o Actions para no primeiro passo.

5. **Acompanhe:**
   ```bash
   gh run list --workflow release.yml --limit 1
   gh run watch <id do run>
   ```
   Leva uns 5 minutos (o instalador do Windows é o mais demorado). No fim a release aparece em
   https://github.com/Arthur-Fuhr/MiniClaude/releases

### Se o envio da tag não disparar o Actions

Rode à mão: GitHub → **Actions** → **release** → **Run workflow** → em "Use workflow from"
escolha a tag (ex.: `v0.6.0`). Ou pelo terminal:

```bash
gh workflow run release.yml --ref v0.6.0
```

### Se algo falhar

- `gh run view <id> --log-failed` mostra o erro.
- Corrija, faça commit e mova a tag pro commit novo:
  ```bash
  git tag -f v0.6.0 && git push -f origin main v0.6.0
  ```
- Se a release já tinha sido criada pela metade, apague antes: `gh release delete v0.6.0 --yes`.

## Como a atualização chega

- **Programa do PC:** confere a última release 1 min depois de abrir e a cada 6 h (ou na
  bandeja: **Procurar atualizações**). Versão nova: baixa o instalador e roda em modo
  silencioso; ele fecha o MiniClaude e abre o novo. Em modo desenvolvimento
  (`python -m miniclaude`) só avisa no log.
- **Firmware:** ao plugar, o PC manda `{"t":"ping"}` e o aparelho responde a versão. Se for
  mais velha que a da release, ou se não responder em 8 s (ESP32 vazio ou com outro programa),
  o PC baixa `miniclaude-firmware.bin` e grava pela USB.
- O repositório precisa continuar **público**: os PCs baixam as releases sem login.
