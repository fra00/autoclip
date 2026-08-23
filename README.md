# AutoClip — Generatore automatico di montaggi video

Analizza i tuoi filmati GoPro / action-cam con **OpenCV**, seleziona automaticamente i segmenti migliori e assembla un **montaggio unico** con transizioni e musica di sottofondo.

> Video verticale per Reels/Shorts? C'è l'esportazione social dedicata (9:16 / 1:1).

![Licenza](https://img.shields.io/badge/licenza-GPL--3.0-blue) ![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab)

---

## Funzionalità

- **Analisi qualità automatica** — 5 metriche OpenCV per frame: nitidezza, colori, stabilità, esposizione, movimento/interesse
- **Selezione intelligente** — i migliori segmenti per la durata target, con penalità forte per scene statiche
- **Transizioni** — `cut` (stream copy, velocissimo) o `crossfade` (dissolvenza incrociata)
- **Musica di sottofondo** — con normalizzazione loudness e fade-out finale
- **Accelerazione GPU** — NVENC NVIDIA opzionale (encoder senza B-frame, senza stutter)
- **Batch multi-cartella** — elabora automaticamente tutte le sottocartelle (es. un giorno di viaggio = una cartella)
- **Interfaccia desktop** — PyQt6: Montaggio singolo, Batch, Esporta social + guida integrata (F1)
- **Esportazione social** — 16:9 nativo, 9:16 verticale (Reels/Shorts), 1:1 quadrato (feed)
- **Clip preferiti** — suffisso `_keep` per forzare l'inclusione di un clip
- **Oscura targhe** — opzionale, via `bike-plate-blur` (cartella configurabile nella UI)
- **CLI completa** — ogni passo è eseguibile da terminale e automatizzabile

---

## Requisiti

- **Windows** 10/11 (altri OS: non testati)
- **Python** 3.11+ (consigliato 3.12)
- **FFmpeg** — incluso nella cartella `ffmpeg/`; se manca, `avvia_ui.bat` lo scarica automaticamente
- NVIDIA GPU (opzionale, per accelerazione NVENC)

---

## Installazione e avvio rapido

```powershell
git clone <url-repo>
cd AutoClip
py -3.12 -m venv .venv
.venv\Scripts\Activate
pip install -r requirements.txt

# Interfaccia grafica
python -m autoclip.gui
```

In alternativa, il file **`avvia_ui.bat`** fa tutto da solo: scarica FFmpeg se manca e avvia la GUI.

---

## Uso rapido

### Interfaccia grafica (consigliata)

```powershell
python -m autoclip.gui
```

Tre tab + guida integrata (pulsante **Aiuto (?)**, scorciatoia **F1**):

1. **Montaggio singolo** — scegli la cartella dei clip, durata, risoluzione, transizione, musica → *Genera montaggio*
2. **Batch (multi-cartella)** — seleziona la cartella radice: ogni sottocartella con video diventa un montaggio (spunta/despunta le cartelle)
3. **Esporta social** — converti un video in 16:9, 9:16 (Reels/Shorts) o 1:1 (feed)

### CLI

```powershell
# Montaggio completo da una cartella
python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60

# Stesso montaggio con transizione crossfade, musica (volume 30%) e GPU
python -m autoclip make -i cartella_clip -o output/finale.mp4 -d 120 --music sottofondo.mp3 --music-volume 0.3 --transition crossfade --gpu

# Batch: ogni sottocartella di ClipTest diventa un montaggio da 180s
python -m autoclip batch -i ClipTest/ -o output/montaggi/ -d 180 --strategy smart_split

# Anteprima batch senza renderizzare
python -m autoclip batch -i ClipTest/ --dry-run -d 180 --strategy smart_split

# Analizza i clip e mostra i punteggi di qualità
python -m autoclip analyze -i cartella_clip

# Ricostruisci il montaggio da una timeline salvata
python -m autoclip assemble -t timeline.json
```

Opzioni principali di `make`/`batch`: `--resolution 1920x1080`, `--transition cut|crossfade`, `--sort-order filename|filedate|score`, `--workers N`, `--gpu/--no-gpu`, `--music file.mp3`, `--music-volume 0.3` (o `30` come percentuale), `--blur --blur-dir <cartella-bike-plate-blur>`, `--traffic-hint`, `-c config.yaml`.

---

## Clip preferiti: suffisso `_keep`

Se un clip è tecnicamente mediocre ma vale la pena includerlo, rinominalo con `_keep`:

```
GX010198.MP4   →   GX010198_keep.MP4
```

Tutti i suoi segmenti ricevono un **bonus +0.25** al punteggio. Utile per filmati scuri/interni di cui però vuoi il contenuto.

---

## Configurazione (YAML)

Tutti i parametri sono configurabili via `config.default.yaml` e sovrascrivibili da CLI. Il file di default contiene i pesi di scoring, la risoluzione, la durata, la strategia batch, il formato audio e le preferenze `_keep`.

---

## Struttura del progetto

```
AutoClip/
├── autoclip/            # pacchetto principale (vedi autoclip/README.md)
│   ├── cli.py           # CLI: make, analyze, assemble, batch
│   ├── gui.py           # interfaccia desktop PyQt6
│   ├── pipeline.py      # orchestratore: ingest → analyze → select → render
│   ├── pipeline_batch.py
│   ├── config.py        # modello di configurazione Pydantic + loader YAML
│   ├── models.py        # Timeline, SourceClip, Segment, Montage, BatchJob...
│   ├── ingest/          # metadati via ffprobe
│   ├── analyze/         # analisi frame, 5 metriche qualità, scene change
│   ├── select/          # strategie di selezione segmenti
│   ├── segment/         # estrazione segmenti via ffmpeg
│   ├── assemble/        # render finale (concat/xfade + audio)
│   │                    # blur targhe via subprocess bike-plate-blur
│   ├── batch/           # discovery cartelle + smart split
│   └── utils/           # risoluzione percorso FFmpeg
├── docs/                # documentazione (vedi docs/README.md)
├── tests/               # suite pytest (101 test)
├── ffmpeg/              # FFmpeg portatile (gitignored, scaricato da avvia_ui.bat)
├── config.default.yaml
└── avvia_ui.bat         # avvio con download automatico FFmpeg
```

---

## Test

```powershell
python -m pytest tests/ -v
```

---

## Licenza

**GPL-3.0** — vedi [LICENSE](LICENSE). FFmpeg è distribuito secondo la sua licenza (build gyan.dev, GPL 3.0): i file sono in `ffmpeg/` con il relativo `LICENSE.txt`.
