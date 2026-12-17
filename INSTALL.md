# Installazione

> English: [INSTALL-EN.md](INSTALL-EN.md)

> Versione minima (modifica 0001). La guida completa, con aggiornamento e disinstallazione collaudati, arriva con la modifica 0008.

## Prerequisiti

- GitHub Copilot CLI.
- Git.
- [uv](https://docs.astral.sh/uv/). Python 3.12 lo gestisce uv: non serve un Python di sistema.

Se vuoi sviluppare il plugin, e non solo usarlo, leggi [CONTRIBUTING.md](CONTRIBUTING.md): spiega come preparare l'ambiente di sviluppo e perché `UV_PROJECT_ENVIRONMENT` deve essere un percorso assoluto.

## Percorso A — marketplace git

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

## Percorso B — clone locale

```text
git clone <URL del repository> LIMET2-Copilot
copilot plugin marketplace add <cartella del clone>
copilot plugin install limet2-copilot@limet2-marketplace
```

Per aggiornare: `git pull`, poi `/restart` in Copilot CLI.

## Setup

Dopo l'installazione si prepara l'ambiente (Python, Qdrant, Ollama, configurazione) con il setup del plugin. Il comando esatto si indica qui quando `scripts/setup.py` è pronto (task T09…T13).

## Verifica

```text
copilot plugin list
```

Il plugin `limet2-copilot` deve risultare abilitato.
