# AutoClip — Generatore automatico di montaggi video

Analizza i filmati GoPro / action-cam con **OpenCV**, seleziona i segmenti migliori e assembla un **montaggio unico** con transizioni e musica di sottofondo.

> Video verticale per Reels/Shorts? C’è l’esportazione social dedicata (9:16 / 1:1).

![Licenza](https://img.shields.io/badge/licenza-GPL--3.0-blue) ![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab)

---

## Funzionalità

- **Analisi qualità** — 6 metriche OpenCV (nitidezza, colore, stabilità, esposizione, movimento, variazione temporale) + bonus opzionale `traffic_hint`
- **Selezione intelligente** — i migliori segmenti per la durata target; le scene statiche sono penalizzate
- **Transizioni** — `cut` (concat veloce) o `crossfade` (dissolvenza)
- **Musica di sottofondo** — volume regolabile (default 30%), loudness normalizzato; audio originale dei clip muto
- **GPU opzionale** — NVENC NVIDIA (`h264_nvenc`)
- **Batch multi-cartella** — una sottocartella = un montaggio, oppure split per minuti di sorgente (`duration_split`)
- **Interfaccia desktop** — PyQt6: Montaggio singolo, Batch, Esporta social + guida (F1)
- **Esportazione social** — 16:9, 9:16 (Reels/Shorts), 1:1 (feed)
- **Clip preferiti** — suffisso `_keep` nel nome file → bonus +0.25 al punteggio
- **Oscura targhe** — opzionale, via progetto esterno `bike-plate-blur` (`blur_plates.py` + venv)
- **CLI** — `make`, `batch`, `analyze`, `assemble`

Guida completa: [docs/guida_utente.md](docs/guida_utente.md).

---

## Requisiti

- **Windows** 10/11
- **Python** 3.11+ (consigliato 3.12; `avvia_ui.bat` usa `py -3.12`)
- **FFmpeg** — cartella `ffmpeg/bin` nel repo; se manca, `avvia_ui.bat` la scarica. In alternativa `C:\ffmpeg\bin` o PATH
- GPU NVIDIA (opzionale, NVENC)

---

## Installazione e avvio

```powershell
git clone https://github.com/fra00/autoclip.git
cd autoclip
py -3.12 -m venv .venv
.venv\Scripts\Activate
pip install -r requirements.txt

# Interfaccia
python -m autoclip.gui
```

Oppure doppio clic su **`avvia_ui.bat`**: scarica FFmpeg se serve e avvia la GUI.

---

## Uso rapido

### Interfaccia (consigliata)

Tre tab + guida **F1**:

1. **Montaggio singolo** — cartella clip, durata, risoluzione, transizione, musica → *Genera montaggio*
2. **Batch (multi-cartella)** — cartella radice; spunta le sottocartelle → *Esegui batch* (o *Dry run*)
3. **Esporta social** — 16:9 / 9:16 / 1:1

### CLI

```powershell
python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60

python -m autoclip make -i cartella_clip -o output/finale.mp4 -d 120 `
  --music sottofondo.mp3 --music-volume 0.3 --transition crossfade --gpu

python -m autoclip batch -i ClipTest/ -o output/montaggi/ -d 180 --strategy duration_split

python -m autoclip batch -i ClipTest/ --dry-run -d 180 --strategy per_folder

python -m autoclip analyze -i cartella_clip

python -m autoclip assemble -t timeline.json
```

Opzioni `make`/`batch`: `--resolution 1920x1080`, `--transition cut|crossfade`, `--sort-order filename|filedate|score`, `--workers N`, `--gpu/--no-gpu`, `--music file.mp3`, `--music-volume 0.3` (o `30`), `--blur --blur-dir <cartella-bike-plate-blur>`, `--traffic-hint`, `-c config.default.yaml`.

---

## Clip preferiti: suffisso `_keep`

```
GX010198.MP4   →   GX010198_keep.MP4
```

I segmenti di quel file ricevono **+0.25** al punteggio (`scoring.preferred_suffixes` in YAML).

---

## Configurazione

Default in [`config.default.yaml`](config.default.yaml), sovrascrivibile con `-c` e flag CLI. Pesi scoring, durata, transizioni, batch, audio, blur.

---

## Struttura

```
autoclip/
├── autoclip/                 # pacchetto (vedi autoclip/README.md)
│   ├── cli.py                # make, analyze, assemble, batch
│   ├── gui.py                # UI PyQt6
│   ├── pipeline.py
│   ├── pipeline_batch.py
│   ├── config.py
│   ├── models.py
│   ├── ingest/               # ffprobe + import GoPro
│   ├── analyze/              # frame, metriche OpenCV, scoring, scene
│   ├── select/               # selezione segmenti
│   ├── segment/              # tagli ffmpeg
│   ├── assemble/             # concat/xfade, audio, blur targhe
│   ├── batch/                # discovery + split
│   └── utils/ffmpeg.py
├── docs/guida_utente.md
├── tests/                    # pytest (120 test)
├── ffmpeg/                   # gitignored; scaricato da avvia_ui.bat
├── config.default.yaml
└── avvia_ui.bat
```

---

## Test

```powershell
python -m pytest tests/ -v
```

---

## Licenza

**GPL-3.0** — [LICENSE](LICENSE). FFmpeg (build gyan.dev) resta nella sua licenza, in `ffmpeg/` dopo il download.
