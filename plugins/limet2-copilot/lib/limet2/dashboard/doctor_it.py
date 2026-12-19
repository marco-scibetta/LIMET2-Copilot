"""Italian wording for the doctor report shown in the dashboard.

The doctor itself speaks English (CLI, logs, tests). The dashboard asks for Italian when the
interface language is Italian; every text not listed here stays in English.
"""

from __future__ import annotations

import re
from typing import Any

TITLES = {
    "Data folder": "Cartella dati",
    "Python environment": "Ambiente Python",
    "Configuration": "Configurazione",
    "Project": "Progetto",
    "Remote repository": "Repository remoto",
    "CEREBRO search": "Ricerca CEREBRO",
    "Agent instructions": "Istruzioni per l'agente",
    "Foreign Graphify": "Graphify esterno",
    "Foreign Qdrant": "Qdrant esterno",
    "Database": "Database",
    "Foreign installations": "Installazioni esterne",
    "File .env": "File .env",
}

# (pattern, replacement); the whole text must match, groups are kept as they are.
_RULES: list[tuple[str, str]] = [
    (r"uv not found in PATH", "uv non trovato nel PATH"),
    (r"install uv: (.*)", r"installa uv: \1"),
    (r"uv >= (.*) required \(found: (.*)\)", r"serve uv >= \1 (trovato: \2)"),
    (r"update uv", "aggiorna uv"),
    (r"run the setup", "esegui il setup"),
    (r"run the setup: it downloads the model", "esegui il setup: scarica il modello"),
    (r"(.*) does not exist", r"\1 non esiste"),
    (r"(.*) is not writable", r"\1 non è scrivibile"),
    (r"fix the folder permissions", "correggi i permessi della cartella"),
    (r"no Python environment at (.*)", r"nessun ambiente Python in \1"),
    (r"environment marker or uv\.lock not readable", "marcatore dell'ambiente o uv.lock non leggibili"),
    (r"repair the environment", "ripara l'ambiente"),
    (r"the environment does not match uv\.lock", "l'ambiente non corrisponde a uv.lock"),
    (r"update the environment", "aggiorna l'ambiente"),
    (r"aligned with uv\.lock \(Python (.*)\)", r"allineato a uv.lock (Python \1)"),
    (r"valid", "valida"),
    (r"fix config\.yaml or the LIMET2_\* variable named above", "correggi config.yaml o la variabile LIMET2_* indicata sopra"),
    (r"running, /readyz answers \((.*)\)", r"in esecuzione, /readyz risponde (\1)"),
    (r"version unknown", "versione non nota"),
    (r"the process runs but /readyz does not answer", "il processo è attivo ma /readyz non risponde"),
    (r"wait a few seconds and run doctor again; if it persists, check the Qdrant log in the data folder",
     "attendi qualche secondo e ripeti la diagnosi; se persiste, controlla il log di Qdrant nella cartella dati"),
    (r"free the port or change infra\.qdrant\.port in config\.yaml", "libera la porta o cambia infra.qdrant.port in config.yaml"),
    (r"external Qdrant not reachable at (.*)", r"Qdrant esterno non raggiungibile su \1"),
    (r"start it or fix infra\.qdrant\.url in config\.yaml", "avvialo o correggi infra.qdrant.url in config.yaml"),
    (r"not running", "non in esecuzione"),
    (r"it starts by itself with the next Copilot session or CEREBRO call", "parte da solo alla prossima sessione Copilot o chiamata a CEREBRO"),
    (r"Ollama does not answer at (.*)", r"Ollama non risponde su \1"),
    (r"start the Ollama application or run `ollama serve`, or fix infra\.ollama\.url in config\.yaml",
     "avvia l'applicazione Ollama o esegui `ollama serve`, oppure correggi infra.ollama.url in config.yaml"),
    (r"Ollama >= (.*) required \(found: (.*)\)", r"serve Ollama >= \1 (trovato: \2)"),
    (r"update Ollama from (.*)", r"aggiorna Ollama da \1"),
    (r"model (.*) is not installed", r"il modello \1 non è installato"),
    (r"test embedding with (.*) failed", r"embedding di prova con \1 non riuscito"),
    (r"check that the model is an embedding model, or change infra\.ollama\.model",
     "verifica che sia un modello di embedding, o cambia infra.ollama.model"),
    (r"(.*) returns (\d+) dimensions, infra\.ollama\.dim is (\d+)", r"\1 restituisce \2 dimensioni, infra.ollama.dim è \3"),
    (r"set infra\.ollama\.dim to (\d+) \(a changed model needs a re-index with --force\)",
     r"imposta infra.ollama.dim a \1 (un modello cambiato richiede un re-index con --force)"),
    (r"Ollama (.*), model (.*), (\d+) dimensions", r"Ollama \1, modello \2, \3 dimensioni"),
    (r"not checked: the Python environment is missing", "non verificato: manca l'ambiente Python"),
    (r"graphifyy (.*) required \(found: (.*)\)", r"serve graphifyy \1 (trovato: \2)"),
    (r"graphify-mcp is missing from the environment", "graphify-mcp manca nell'ambiente"),
    (r"GitHub Copilot CLI \(`copilot`\) not found in PATH", "GitHub Copilot CLI (`copilot`) non trovato nel PATH"),
    (r"install it, or run doctor from a shell where it is available", "installalo, o esegui la diagnosi da una shell in cui è disponibile"),
    (r"`copilot plugin list` failed", "`copilot plugin list` non riuscito"),
    (r"run it by hand to see the error", "eseguilo a mano per vedere l'errore"),
    (r"(.*) is not in the installed plugins", r"\1 non è tra i plugin installati"),
    (r"install it from the marketplace", "installalo dal marketplace"),
    (r"(.*) is installed but disabled", r"\1 è installato ma disattivato"),
    (r"(.*) is not in the installed plugins", r"\1 non è tra i plugin installati"),
    (r"install it from the marketplace", "installalo dal marketplace"),
    (r"model (.*) is not installed", r"il modello \1 non è installato"),
    (r"(.*) returns (\d+) dimensions, infra\.ollama\.dim is (\d+)", r"\1 restituisce \2 dimensioni, infra.ollama.dim è \3"),
    (r"enable it", "attivalo"),
    (r"fix projects\.json", "correggi projects.json"),
    (r"pass the slug of a registered project", "indica lo slug di un progetto registrato"),
    (r"project (\S+)", r"progetto \1"),
    (r"the database of (.*) is not enabled \(db\.enabled\)", r"il database di \1 non è abilitato (db.enabled)"),
    (r"fix the db\.\* settings of (.*)", r"correggi le impostazioni db.* di \1"),
    (r"set the password from the dashboard or with the LIMET2_\* variable", "imposta la password dalla dashboard o con la variabile LIMET2_*"),
    (r"connection failed \((.*)\) to (.*)", r"connessione non riuscita (\1) verso \2"),
    (r"check that the server is up and the credentials are right", "verifica che il server sia attivo e le credenziali giuste"),
    (r"test query failed \((.*)\) on (.*)", r"query di prova non riuscita (\1) su \2"),
    (r"check the user's permissions", "controlla i permessi dell'utente"),
    (r"read-only connection works \((.*)\)", r"la connessione in sola lettura funziona (\1)"),
    (r"connected to (\S+) as (\S*) \(mode (\w+)\)", r"collegato a \1 come \2 (modalità \3)"),
    (r"connected to (\S+), but the token cannot push", r"collegato a \1, ma il token non può scrivere"),
    (r"use a token with write access, or set vcs\.mode to read", "usa un token con accesso in scrittura, oppure imposta vcs.mode su read"),
    (r"project (\S+) has no index yet", r"il progetto \1 non ha ancora un indice"),
    (r"the index of (\S+) is empty", r"l'indice di \1 è vuoto"),
    (r"index it: (.*)", r"indicizzalo: \1"),
    (r"control query failed: (.*)", r"query di controllo non riuscita: \1"),
    (r"check Qdrant and Ollama above", "controlla Qdrant e Ollama qui sopra"),
    (r"the control query returned nothing", "la query di controllo non ha restituito nulla"),
    (r"re-index: (.*)", r"re-index: \1"),
    (r"first result: (.*) \(score (.*)\)", r"primo risultato: \1 (punteggio \2)"),
    (r"project (\S+) has no root folder", r"il progetto \1 non ha una cartella radice"),
    (r"block up to date in (.*)", r"blocco aggiornato in \1"),
    (r"the block in (.*) is out of date", r"il blocco in \1 non è aggiornato"),
    (r"no instruction block: the always-on rules do not reach the agent", "nessun blocco di istruzioni: le regole sempre attive non arrivano all'agente"),
    (r"run `(.*)` \(or `(.*)`\)", r"esegui `\1` (oppure `\2`)"),
    (r"a graphify in PATH \((.*)\) is ignored: the plugin uses its own", r"un graphify nel PATH (\1) è ignorato: il plugin usa il suo"),
    (r"valid", "valida"),
    (r"fix config\.yaml or the LIMET2_\* variable named above", "correggi config.yaml o la variabile LIMET2_* indicata sopra"),
    (r"running, /readyz answers \((.*)\)", r"in esecuzione, /readyz risponde (\1)"),
    (r"the process runs but /readyz does not answer", "il processo è attivo ma /readyz non risponde"),
    (r"wait a few seconds and run doctor again; if it persists, check the Qdrant log in the data folder", "attendi qualche secondo e rilancia la diagnostica; se persiste, controlla il log di Qdrant nella cartella dati"),
    (r"free the port or change infra\.qdrant\.port in config\.yaml", "libera la porta o cambia infra.qdrant.port in config.yaml"),
    (r"external Qdrant not reachable at (.*)", r"Qdrant esterno non raggiungibile su \1"),
    (r"start it or fix infra\.qdrant\.url in config\.yaml", "avvialo o correggi infra.qdrant.url in config.yaml"),
    (r"test embedding with (.*) failed", r"embedding di prova con \1 non riuscito"),
    (r"check that the model is an embedding model, or change infra\.ollama\.model", "verifica che il modello sia di embedding, oppure cambia infra.ollama.model"),
    (r"Ollama (.*), model (.*), (\d+) dimensions", r"Ollama \1, modello \2, \3 dimensioni"),
    (r"not checked: the Python environment is missing", "non verificato: manca l'ambiente Python"),
    (r"GitHub Copilot CLI \(`copilot`\) not found in PATH", "GitHub Copilot CLI (`copilot`) non trovato nel PATH"),
    (r"install it, or run doctor from a shell where it is available", "installalo, oppure lancia la diagnostica da una shell dove è disponibile"),
    (r"`copilot plugin list` failed", "`copilot plugin list` non riuscito"),
    (r"run it by hand to see the error", "lancialo a mano per vedere l'errore"),
    (r"(.*) is installed but disabled", r"\1 è installato ma disattivato"),
    (r"(.*) is not in the installed plugins", r"\1 non è tra i plugin installati"),
    (r"install it from the marketplace", "installalo dal marketplace"),
    (r"model (.*) is not installed", r"il modello \1 non è installato"),
    (r"(.*) returns (\d+) dimensions, infra\.ollama\.dim is (\d+)", r"\1 restituisce \2 dimensioni, infra.ollama.dim è \3"),
    (r"enable it", "attivalo"),
    (r"pass the slug of a registered project", "indica lo slug di un progetto registrato"),
    (r"project (\S+)", r"progetto \1"),
    (r"the database of (\S+) is not enabled \(db\.enabled\)", r"il database di \1 non è abilitato (db.enabled)"),
    (r"fix the db\.\* settings of (\S+)", r"correggi le impostazioni db.* di \1"),
    (r"set the password from the dashboard or with the LIMET2_\* variable", "imposta la password dalla dashboard o con la variabile LIMET2_*"),
    (r"connection failed \((.*)\) to (.*)", r"connessione non riuscita (\1) a \2"),
    (r"check that the server is up and the credentials are right", "verifica che il server sia attivo e le credenziali corrette"),
    (r"test query failed \((.*)\) on (.*)", r"query di prova non riuscita (\1) su \2"),
    (r"check the user's permissions", "verifica i permessi dell'utente"),
    (r"read-only connection works \((.*)\)", r"la connessione in sola lettura funziona (\1)"),
    (r"project (\S+) has no index yet", r"il progetto \1 non ha ancora un indice"),
    (r"the index of (\S+) is empty", r"l'indice di \1 è vuoto"),
    (r"index it: (.*)", r"indicizzalo: \1"),
    (r"control query failed: (.*)", r"query di controllo non riuscita: \1"),
    (r"check Qdrant and Ollama above", "controlla Qdrant e Ollama qui sopra"),
    (r"the control query returned nothing", "la query di controllo non ha restituito nulla"),
    (r"re-index: (.*)", r"re-indicizza: \1"),
    (r"not run: Qdrant or Ollama is not healthy", "non eseguito: Qdrant o Ollama non sono in salute"),
    (r"the check timed out after (.*) s", r"il controllo è scaduto dopo \1 s"),
    (r"the check failed \((.*)\)", r"il controllo non è riuscito (\1)"),
    (r"(\w+) is set but ignored: use config\.yaml or LIMET2_\* variables", r"\1 è impostata ma ignorata: usa config.yaml o le variabili LIMET2_*"),
    (r"(.*) is ignored: the plugin never reads \.env files", r"\1 è ignorato: il plugin non legge mai i file .env"),    (r"something listens on port (\d+) \(default Qdrant port\): it is ignored", r"qualcosa è in ascolto sulla porta \1 (porta predefinita di Qdrant): viene ignorato"),
]
_COMPILED = [(re.compile(pattern, re.DOTALL), repl) for pattern, repl in _RULES]


def translate(text: str) -> str:
    for pattern, repl in _COMPILED:
        if pattern.fullmatch(text):
            return pattern.sub(repl, text)
    return text


def localize(report: dict[str, Any]) -> dict[str, Any]:
    """The same report with titles, causes and remedies in Italian where a translation exists."""
    checks = []
    for check in report.get("checks", []):
        item = dict(check)
        item["title"] = TITLES.get(item.get("title", ""), item.get("title", ""))
        for field in ("cause", "remedy"):
            if isinstance(item.get(field), str):
                item[field] = translate(item[field])
        checks.append(item)
    return {**report, "checks": checks}
