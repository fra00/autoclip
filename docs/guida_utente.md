# Guida utente — AutoClip

AutoClip genera **montaggi video** dai filmati GoPro / action-cam. Analizza i clip con OpenCV, sceglie i segmenti migliori per la durata che imposti e li unisce con transizioni e musica di sottofondo.

In-app: pulsante **Aiuto (?)** o tasto **F1**.

---

## Indice

1. [Installazione](#1-installazione)
2. [Primo avvio](#2-primo-avvio)
3. [Tab Montaggio singolo](#3-tab-montaggio-singolo)
4. [Tab Batch](#4-tab-batch)
5. [Tab Esporta social](#5-tab-esporta-social)
6. [Importa da GoPro](#6-importa-da-gopro)
7. [Suffisso `_keep`](#7-suffisso-_keep)
8. [GPU](#8-gpu)
9. [Configurazione YAML](#9-configurazione-yaml)
10. [CLI](#10-cli)
11. [Problemi frequenti](#11-problemi-frequenti)

---

## 1. Installazione

### Requisiti

- **Windows** 10/11
- **Python 3.11+** (consigliato **3.12**; `avvia_ui.bat` lancia `py -3.12`)
- **FFmpeg** — se manca, `avvia_ui.bat` lo scarica in `ffmpeg\bin`. Altrimenti `C:\ffmpeg\bin` o il PATH
- GPU NVIDIA (opzionale, NVENC)

### Passi

```powershell
git clone https://github.com/fra00/autoclip.git
cd autoclip
py -3.12 -m venv .venv
.venv\Scripts\Activate
pip install -r requirements.txt
python -m autoclip.gui
```

In alternativa: **`avvia_ui.bat`** (FFmpeg automatico + GUI).

Senza interfaccia:

```powershell
python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60
```

---

## 2. Primo avvio

Tre tab:

- **Montaggio singolo** — un montaggio da una cartella (o file selezionati)
- **Batch (multi-cartella)** — un montaggio per sottocartella, o split per minuti di sorgente
- **Esporta social** — 16:9 / 9:16 / 1:1 da un video già pronto

L’UI ricorda cartelle, musica, volume, blur e preferenze.

Toolbar: **Aiuto (?)** (F1) e **Importa** (GoPro USB o Wi-Fi).

---

## 3. Tab Montaggio singolo

### 3.1 Input

- **Sfoglia** la cartella dei clip
- Lista con nome, dimensione, durata; durata totale in fondo
- **Seleziona tutti** / **Deseleziona tutti**; Ctrl+click per un sottoinsieme
- Se non selezioni file, usa tutti i video della cartella

### 3.2 Impostazioni

| Controllo | Cosa fa |
|---|---|
| **Durata** | Durata target del montaggio (secondi) |
| **Risoluzione** | `1920x1080`, `2560x1440`, `3840x2160`, `1280x720`, `originale` |
| **Transizione** | **Cut** (`cut`) o **Crossfade** (`crossfade`, 0,5 s) |
| **Ordine** | Nome file, data file, punteggio |
| **Worker** | Thread paralleli (`Auto` = 0) |
| **Accelerazione GPU (NVENC)** | Encoder NVIDIA |
| **Favorisci pezzi con altre moto** | Bonus empirico `traffic_hint` (spento di default, non è YOLO) |
| **Oscura targhe** | Cartella di `bike-plate-blur` + spunta per attivare |
| **Musica** | Cartella + brano + **Volume** (0–100%, default 30%). Audio originale dei clip muto |
| **Nome output** | File in `output/` (vuoto = nome automatico) |

Pulsanti: **Genera montaggio** / **Ferma**.

### 3.3 Scoring

Analisi a 2 fps. Pesi di default:

| Metrica | Peso | Ruolo |
|---|---|---|
| Nitidezza (`sharpness`) | 15% | Fuoco e dettaglio |
| Colore (`colorfulness`) | 25% | Saturazione / varietà |
| Stabilità (`stability`) | 5% | Poco rumore da vibrazione |
| Esposizione (`exposure`) | 10% | Luminosità |
| Movimento (`motion_interest`) | 25% | Scena dinamica |
| Variazione temporale (`temporal_variation`) | 20% | Cambi in inquadratura |
| Traffico (`traffic_hint`) | +10% se attivo | Flusso residuo + colori non-paesaggio |

Scene ferme: `motion_interest` + `temporal_variation` = 45%. File `*_keep.*` → **+0.25**.

### 3.4 Oscura targhe

1. **Sfoglia** la cartella di **bike-plate-blur** (deve contenere `blur_plates.py` e `venv\Scripts\python.exe`)
2. Lo stato sotto il percorso dice se è pronta
3. Spunta **Oscura le targhe nel montaggio**

Avviene **dopo i tagli e prima dei fade**, una volta sul concat. Non tocca i file GoPro. Repo separato: non serve il torch di AutoClip.

---

## 4. Tab Batch

Cartella **radice** con sottocartelle di video. Lista con clip e dimensione; spunta quali elaborare (nessuna spunta = tutte).

### Strategie

| UI | Flag CLI | Comportamento |
|---|---|---|
| Una cartella = un montaggio | `per_folder` | Un mp4 per sottocartella |
| Divisione per durata sorgente | `duration_split` | Accumula clip fino a **Min sorgente** (default 30 min), poi nuovo montaggio |

**Ricorsivo** cerca anche più in profondità. Risoluzione, transizione, GPU, worker, musica, volume, moto, targhe: come il tab singolo.

**Dry run** elenca gli output senza render. **Esegui batch** li produce in sequenza in `output/`. **Ferma** interrompe.

---

## 5. Tab Esporta social

Scegli un video dalla lista (anteprima Play/Pausa).

| Formato | Uscita |
|---|---|
| Orizzontale 16:9 | 1920×1080 |
| Verticale 9:16 (Reels/Shorts) | 1080×1920, crop centrale |
| Quadrato 1:1 | 1080×1080 |

H.264 (`libx264`), CRF 28, 30 fps, AAC 192 kb/s, faststart. Cartella **`exported/`**.

**Max per parte (MB)**: se il file supera la soglia, split sui keyframe (senza ricodifica). Vuoto = nessun split.

Il 9:16 tiene circa 1/3 del quadro 16:9; il 1:1 circa il 56%.

---

## 6. Importa da GoPro

Toolbar **Importa** → **Da GoPro — USB** o **Da GoPro — Wi-Fi**.

**HERO12+ in USB** usano MTP, non un disco. Un lettore SD è più veloce (unità normale).

### Wi-Fi

1. Niente cavo USB; Wi-Fi sulla camera; PC sulla rete **GPxxxxx**
2. **Cerca GoPro (Wi-Fi)** → seleziona clip → **Avvia import**
3. Circa 5–10 MB/s; niente anteprima fluida in Wi-Fi

### USB / lettore SD

1. Cavo (camera accesa) o scheda nel lettore
2. Destinazione → **Cerca GoPro (USB)** (disco poi MTP)
3. Opzione **Raggruppa per giorno**; Ctrl+click; anteprima (MTP: scarico temporaneo)
4. **Avvia import** → cartella `GOPRO_YYYYMMDD_HHMM`
5. **Apri in Montaggio singolo** oppure **Apri in Batch** se raggruppato per giorno

I file non vengono modificati. Già presenti: skip, oppure **Sovrascrivi**. **Annulla** ferma (MTP: toglie il parziale).

---

## 7. Suffisso `_keep`

```
GX010198.MP4   →   GX010198_keep.MP4
```

Bonus **+0.25** (`scoring.preferred_suffixes` in YAML).

---

## 8. GPU

Spunta **Accelerazione GPU (NVENC)** oppure `--gpu`. Serve NVIDIA con NVENC e driver aggiornati (`nvidia-smi`). Encoder `h264_nvenc`. Senza GPU: `libx264`.

---

## 9. Configurazione YAML

File: `config.default.yaml` (override: `-c` e flag CLI).

```yaml
duration: 120
output: montage.mp4
resolution: null          # oppure "1920x1080"
transition: cut           # cut | crossfade
transition_duration: 0.5
sort_order: filename      # filename | filedate | score
gpu: false

analysis:
  scene_detector: adaptive
  scene_threshold: 27.0
  window_duration: 3.0
  window_overlap: 0.5

scoring:
  weights:
    sharpness: 0.15
    colorfulness: 0.25
    stability: 0.05
    exposure: 0.10
    motion_interest: 0.25
    temporal_variation: 0.20
    traffic_hint: 0.10
  min_score: 0.3
  preferred_suffixes:
    _keep: 0.25
  use_traffic_hint: false

segment:
  min_duration: 2.0
  max_duration: 15.0

audio:
  mute_original: true
  background_music: null
  music_volume: 0.3
  normalize: true
  target_loudness: -14

batch:
  strategy: per_folder    # per_folder | duration_split
  min_source_minutes: 30.0
  dry_run: false
  recursive: false

blur:
  enabled: false
  tool_dir: null          # cartella bike-plate-blur
```

| Chiave | Default | Note |
|---|---|---|
| `duration` | 120 | Secondi di montaggio |
| `transition` | cut | `cut` o `crossfade` |
| `audio.music_volume` | 0.3 | 0.0–1.0 |
| `scoring.min_score` | 0.3 | Sotto soglia = scartato |
| `blur.tool_dir` | null | Cartella con `blur_plates.py` + venv |

---

## 10. CLI

```powershell
python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60

python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
  --transition crossfade --music sottofondo.mp3 --music-volume 30

python -m autoclip make -i cartella_clip -o output/ultra.mp4 -d 120 `
  --resolution 3840x2160 --gpu

python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
  --blur --blur-dir C:\OpenCode\bike-plate-blur

python -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
  --traffic-hint

python -m autoclip batch -i CartellaRadice -o output/montaggi/ -d 180
python -m autoclip batch -i CartellaRadice -d 60 --strategy duration_split
python -m autoclip batch -i CartellaRadice --dry-run -d 60 --strategy per_folder
python -m autoclip batch -i CartellaRadice -d 120 --recursive

python -m autoclip analyze -i cartella_clip
python -m autoclip assemble -t timeline.json
```

`--music-volume` accetta `0.0–1.0` oppure percentuale (`30` = 30%).

Altri flag: `--sort-order filename|filedate|score`, `--workers N`, `--gpu/--no-gpu`, `-c config.default.yaml`.

---

## 11. Problemi frequenti

**FFmpeg non trovato**  
Usa `avvia_ui.bat` (popola `ffmpeg\bin`) oppure installa FFmpeg in `C:\ffmpeg\bin`. AutoClip prova anche il PATH.

**Oscura targhe: manca `blur_plates.py` / venv**  
Seleziona la root di bike-plate-blur (`blur_plates.py` + `venv\Scripts\python.exe`).

**Un clip non entra nel montaggio**  
Punteggio sotto `min_score`, formato non supportato (`.mp4` `.mov` `.avi` `.mkv` `.mts` `.m2ts` `.mpg` `.mpeg`), o clip più corto di 2 s. Forza con `_keep`.

**Output a scatti**  
Aggiorna AutoClip; NVENC è configurato senza B-frame problematici.

**Analisi lenta**  
`--gpu` accelera solo l’encode, non l’analisi OpenCV. Meno worker se finisce la RAM (4K HEVC).

**Memoria**  
`Worker` = 1, chiudi altri programmi.

---

*AutoClip — montaggi automatici da action-cam*
