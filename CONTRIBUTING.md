# Contribuire

Sviluppo di LIMET2-Copilot. Le regole qui vincolano lo sviluppo; gli utenti del plugin leggono [INSTALL.md](INSTALL.md).

## Regole di base

- Python solo con `uv` e Python 3.12 managed. Niente `pip` e niente Python di sistema.
- Nessuna traccia di Claude in `plugins/limet2-copilot/`.
- Il plugin non contiene stato: lo stato vive in `LIMET2_HOME` (BUG-16).

## Ambiente di sviluppo (AMB-02)

- `LIMET2_HOME` è `<repo>/.dev-home`, ignorata da git.
- Qdrant è il container Docker su `localhost:6333`. In sviluppo non si usa il Qdrant nativo del plugin (porta 6433).
- I test scrivono solo in collection `CRB_l2c_test_<run>_*` e le cancellano alla fine.
- Le collection esistenti non si scrivono, non si cancellano e non si re-indicizzano.

## Comandi

Dalla radice del repository, in PowerShell:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD\.dev-home\venv"
uv sync --project plugins/limet2-copilot
```

In bash (Linux, macOS):

```bash
export UV_PROJECT_ENVIRONMENT="$PWD/.dev-home/venv"
uv sync --project plugins/limet2-copilot
```

### Il percorso del venv deve essere assoluto

Non scrivere `UV_PROJECT_ENVIRONMENT=".dev-home\venv"` (relativo). Con `--project plugins/limet2-copilot`, uv calcola il percorso a partire dalla cartella del plugin, non dalla radice del repo. Il venv nascerebbe in `plugins/limet2-copilot/.dev-home/venv`, cioè dentro il plugin, che non deve contenere stato (regola RM-06, DC-16). `$PWD` lo rende assoluto, quindi lancia i comandi dalla radice del repo.

Se hai già creato il venv nel posto sbagliato:

```powershell
Remove-Item -Recurse -Force plugins/limet2-copilot/.dev-home
```

Poi imposta la variabile con il percorso assoluto e rilancia `uv sync`. Per controllare, `uv run --project plugins/limet2-copilot --frozen python -c "import sys; print(sys.prefix)"` deve stampare un percorso che finisce con `.dev-home\venv` e non contiene `plugins`. La variabile vale solo nella finestra di PowerShell in cui la imposti: ripetila a ogni nuova finestra.

Test (forma completa, DEC-59):

```powershell
uv run --project plugins/limet2-copilot --frozen pytest tests/unit
uv run --project plugins/limet2-copilot --frozen pytest tests/<area>/test_x.py
uv run --project plugins/limet2-copilot --frozen pytest tests/<area>/test_x.py::test_y
```

Marcatori: `qdrant`, `postgres`, `ollama`, `copilot`, `slow`. Senza il servizio il test si salta con il motivo.

## Provare il plugin con Copilot CLI

```powershell
copilot --plugin-dir plugins/limet2-copilot
```

Durante lo sviluppo disattiva la copia installata, altrimenti sono attive insieme (RSK-23):

```powershell
copilot plugin disable limet2-copilot
```

Controlla con `copilot plugin list` che sia caricato solo il plugin di `--plugin-dir`.

## Versioni

Il tag `vX.Y.Z` coincide con `version` di `plugin.json`, di `marketplace.json` (`metadata.version` e `plugins[].version`) e di `pyproject.toml`. Aggiorna `CHANGELOG.md` a ogni versione.
