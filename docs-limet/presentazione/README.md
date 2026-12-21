# Presentazione di LIMET2-Copilot

![LIMET2-Copilot: il metodo, la memoria e i guardrail che trasformano l'assistente AI in una squadra affidabile](assets/img/limet-cover.png)

Una presentazione animata di 30 slide. Spiega cos'è LIMET2-Copilot in modo comprensibile sia a chi sviluppa sia a chi gestisce i progetti.

Esiste in due lingue: italiano (`index.html`) e inglese (`index-EN.html`). La versione inglese è pubblicata online: <https://marco-scibetta.github.io/LIMET2-Copilot/>.

## Come aprirla

1. Scarica o clona il repository.
2. Apri `docs-limet/presentazione/index.html` (italiano) o `index-EN.html` (inglese) con un doppio clic.

Funziona con Edge, Chrome, Brave e Firefox. Non serve installare nulla né essere connessi a internet: font, immagini e animazioni sono tutti nel file o nella cartella `assets/`.

> Su GitHub i file `.html` appaiono come codice sorgente. Per vedere le slide aprile dal tuo computer oppure, per l'inglese, usa l'indirizzo online.

## Versione online (GitHub Pages)

Il workflow `.github/workflows/pages.yml` pubblica su GitHub Pages solo la versione inglese: `index-EN.html` diventa la pagina principale del sito, insieme a font e immagini che usa. La versione italiana resta nel repository e non viene pubblicata.

La pubblicazione parte da sola a ogni push su `main` che modifica questa cartella. Si può anche avviare a mano dalla scheda Actions (workflow "Pages"). Serve che nelle impostazioni del repository, alla voce Pages, la sorgente sia "GitHub Actions".

## Comandi

| Azione | Tasti |
| --- | --- |
| Slide successiva | Freccia destra o giù, Spazio, Pagina giù, rotellina del mouse, swipe |
| Slide precedente | Freccia sinistra o su, Pagina su |
| Prima / ultima slide | Home / Fine |
| Note del relatore | `T`; `Esc` per chiuderle |
| Esporta in PDF | `P`, poi scegli "Salva come PDF" |
| Andare a una slide | Aggiungi `#N` all'indirizzo, per esempio `index.html#12` |

In basso a sinistra il contatore mostra la slide corrente, il totale e quante ne mancano. Le note contengono il discorso per ogni slide e un suggerimento "Per i manager".

## Struttura

| Capitolo | Slide | Contenuto |
| --- | --- | --- |
| Introduzione | 1–4 | Il problema, cos'è il plugin, la metafora dell'alveare |
| Metodo | 5–7 | Il ciclo LIMET, le nove regole, l'architettura |
| La squadra | 8–11 | Skill, agenti, hook e guardrail |
| CEREBRO | 12–17 | La memoria del progetto e il database vettoriale |
| Graphify | 18–23 | La mappa del codice e l'analisi d'impatto |
| Piattaforma | 24–26 | Server MCP, dashboard, installazione |
| Visione | 27–30 | In numeri, come è nato, cosa non fa, chiusura |

## File

| Percorso | Contenuto |
| --- | --- |
| `index.html` | Tutta la presentazione: slide, stili e script |
| `index-EN.html` | La stessa presentazione in inglese, pubblicata su GitHub Pages |
| `assets/img/limet-logo.svg` | Il logo: celle esagonali e api, cioè tanti piccoli agenti e skill che collaborano |
| `assets/img/limet-cover.png` | Immagine di copertina della versione italiana |
| `assets/img/limet-hero-EN.svg` | Intestazione animata del README principale, in inglese |
| `assets/img/limet-cover-EN.png` | Copertina inglese: anteprima quando si condivide il link delle slide o del repository |
| `assets/img/limet-tour-EN.png` | Anteprima di sei slide inglesi, usata nel README principale |
| `assets/img/limet-cycle-EN.svg` | Il ciclo LIMET animato, in inglese, usato nel README principale |
| `assets/img/dashboard.png` | Schermata reale della home della dashboard, in italiano (slide 25 di `index.html`) |
| `assets/img/dashboard-EN.png` | La stessa schermata in inglese (slide 25 di `index-EN.html`, pubblicata su GitHub Pages) |
| `assets/fonts/` | Font Inter e JetBrains Mono, con le licenze OFL |

## Crediti

- Il motore delle slide è basato sul template [Presentation Chef](https://github.com/sacredvoid/presentation-chef) (licenza MIT, vedi `assets/LICENSE-presentation-chef.txt`), con colori e componenti adattati.
- Font [Inter](https://rsms.me/inter/) e [JetBrains Mono](https://www.jetbrains.com/lp/mono/), licenza SIL Open Font License 1.1.
- Logo, icone e illustrazioni sono stati disegnati apposta per questa presentazione.
