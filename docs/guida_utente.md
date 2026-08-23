# Guida utente — AutoClip

AutoClip genera automaticamente **montaggi video** dai tuoi filmati GoPro / action-cam di viaggio. Analizza i clip con OpenCV (nitidezza, colore, movimento, esposizione, etc.), seleziona i segmenti migliori in base alla durata desiderata, e assembla il montaggio finale con transizioni e musica di sottofondo.

---

## Indice

1. [Installazione](#1-installazione)
2. [Primo avvio](#2-primo-avvio)
3. [Interfaccia — Tab Montaggio singolo](#3-tab-montaggio-singolo)
4. [Interfaccia — Tab Batch](#4-tab-batch)
5. [Interfaccia — Tab Esporta social](#5-tab-esporta-social)
6. [Importa da GoPro](#6-importa-da-gopro)
7. [Suffisso `_keep` per file preferiti](#7-suffisso-_keep-per-file-preferiti)
8. [Accelerazione GPU](#8-accelerazione-gpu)
9. [Configurazione avanzata (YAML)](#9-configurazione-avanzata)
10. [CLI — Uso da riga di comando](#10-cli)
11. [Risoluzione problemi](#11-risoluzione-problemi)

---

## 1. Installazione

### Requisiti

- **Windows** 10/11
- **Python 3.12** (scaricabile da [python.org](https://www.python.org/downloads/))
- **FFmpeg** (scaricabile da [ffmpeg.org](https://ffmpeg.org/download.html))
- NVIDIA GPU (opzionale, per accelerazione NVENC)

### Passi

1. **Scarica** o clona il progetto in una cartella (es. `C:\AutoClip`)
2. **Apri un terminale** (PowerShell) nella cartella del progetto
3. **Crea un ambiente virtuale** (consigliato):
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate
   ```
4. **Installa le dipendenze**:
   ```powershell
   pip install -r requirements.txt
   ```
5. **Verifica FFmpeg**: assicurati che `C:\ffmpeg\bin\ffmpeg.EXE` esista, oppure modifica il percorso in `autoclip/utils/ffmpeg.py`
6. **Avvia l'interfaccia**:
   ```powershell
   py -3.12 -m autoclip.gui
   ```

### Avvio rapido (senza interfaccia)

```powershell
py -3.12 -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60
```

---

## 2. Primo avvio

All'avvio dell'interfaccia si aprono tre tab:

- **Montaggio singolo** — crea un montaggio da una o più cartelle/clip
- **Batch** — elabora tutte le sottocartelle in sequenza, producendo un montaggio per ciascuna
- **Esporta social** — converte un video per social (H.264 1080p) con opzione formato verticale 9:16

L'interfaccia ricorda le impostazioni dell'ultima sessione (cartelle, musica, preferenze).

---

## 3. Tab Montaggio singolo

Crea un montaggio partendo da una o più cartelle di clip.

### 3.1 Selezione input

- **Input**: clicca "Sfoglia" o scrivi il percorso di una cartella con video
- Puoi selezionare anche **cartelle multiple** o file specifici
- La lista mostra:
  - Nome file
  - Dimensione in MB
  - Durata (mm:ss)
  - **Durata totale selezionata** in fondo

### 3.2 Opzioni montaggio

| Opzione | Descrizione |
|---|---|
| **Durata target** | Quanto deve durare il montaggio finale (secondi) |
| **Risoluzione** | `1920x1080`, `2560x1440`, `3840x2160`, `1280x720` o `originale` |
| **Transizione** | `Cut` (taglio netto) o `Crossfade` (dissolvenza incrociata, 0.5s) |
| **Ordinamento** | `Nome file` (cronologico), `Data file`, `Punteggio` (migliori prima) |
| **Worker** | Numero di thread paralleli (`Auto` = fino a 4) |
| **GPU** | Abilita accelerazione NVENC (se hai GPU NVIDIA) |
| **Favorisci pezzi con altre moto** | Opzionale, spento di default: bonus empirico (non YOLO) per scene con altro traffico |
| **Oscura targhe** | Opzionale: cartella di `bike-plate-blur` + casella per attivare |
| **Musica** | Seleziona cartella musica, scegli un brano e regola il **volume** (0–100%, default 30%). L'audio originale dei clip resta muto |

### 3.3 Come funziona la selezione

1. **Analisi**: ogni clip viene analizzato a 2 fps, estraendo 7 metriche:

   | Metrica | Peso | Cosa valuta |
   |---|---|---|
   | Nitidezza (sharpness) | 15% | Messa a fuoco, dettaglio |
   | Vivacità colore (colorfulness) | 25% | Saturazione, varietà cromatica |
   | Stabilità (stability) | 5% | Assenza di vibrazioni |
   | Esposizione (exposure) | 10% | Luminosità corretta |
   | Movimento interessante (motion_interest) | 25% | Scena dinamica (curva, sorpasso) |
   | Variazione temporale (temporal_variation) | 20% | Cambiamenti nella scena |
   | Traffico empirico (traffic_hint) | +10% se attivo | Opzionale in UI: oggetti che si muovono *diverso* dalla camera + colori non-paesaggio. Non è un detector. |

   Scene statiche (parcheggio, camera ferma) vengono penalizzate (motion_interest + temporal_variation = 45%). Spunta **Favorisci pezzi con altre moto** in Impostazioni per il bonus `traffic_hint`; se è spento lo scoring è solo le 6 metriche.

2. **Selezione**: sceglie i segmenti con punteggio più alto fino a raggiungere la durata target
3. **Assemblaggio**: estrae i segmenti, oscura le targhe (se attivo), applica transizioni e aggiunge musica

### 3.4 Elenco file

- La lista mostra nome, dimensione (MB) e durata (mm:ss) di ogni clip trovato
- Usa **Ctrl+click** per selezionare più clip, oppure **"Seleziona tutti / Deseleziona tutti"**
- In fondo alla lista viene mostrata la **durata totale selezionata**
- I file con suffisso `_keep` ricevono un bonus di punteggio (vedi [§7](#7-suffisso-_keep-per-file-preferiti))

### 3.5 Esecuzione

1. Configura le opzioni
2. Clicca **"Avvia"**
3. La barra di progresso e il log mostrano lo stato:
   ```
   Lettura metadata 4 clip...
   Analyzing clips (workers=auto)...
     [1/4] Analisi completata
   Selecting segments (target: 300.0s)...
     Selected 100 segments (300.0s total)
   Rendering montage...
     Estrazione 100 segmenti...
     Assemblaggio con crossfade...
     Aggiunta musica di sottofondo...
   Done: output/montage.mp4
   ```
4. Al termine, il montaggio viene riprodotto automaticamente nell'anteprima
5. Puoi fermare l'esecuzione in qualsiasi momento con **"Ferma"**
6. Se l'esecuzione viene interrotta (es. standby), l'applicazione chiede **"Riprendere monitoraggio?"** al riavvio

### 3.6 Oscura targhe

Sezione **Oscura targhe** (stessa su Montaggio singolo e Batch):

1. **Sfoglia** e seleziona la cartella del progetto `bike-plate-blur` (deve contenere `blur_plates.py` e il `venv`)
2. Lo stato sotto il percorso indica se la cartella è pronta
3. Spunta **Oscura le targhe nel montaggio** per attivarlo su questo job

Il percorso resta salvato tra una sessione e l'altra. L'oscuramento avviene dopo i tagli e **prima** dei fade, con una sola chiamata al tool esterno (non modifica i file GoPro originali). Serve il venv di bike-plate-blur, non quello di AutoClip.

---

## 4. Tab Batch

Elabora più cartelle in sequenza, producendo un montaggio per ciascuna.

### 4.1 Selezione radice

- Scegli una **cartella radice** che contiene le sottocartelle con i video
- Esempio: `ClipTest/` → contiene `20250527 Cannakale/`, `20250531 Goreme/`, ...
- Clicca **"Sfoglia"** o scrivi il percorso

### 4.2 Selezione cartelle (novità)

- Dopo aver scelto la radice, viene mostrata la **lista delle sottocartelle trovate** con numero di clip e dimensione
- **Spunta le cartelle** che vuoi elaborare (usa Ctrl+click per selezionare/deselezionare multipli)
- **Se non spunti nessuna**, vengono elaborate tutte
- Comodo per saltare cartelle poco interessanti senza spostare file

### 4.3 Strategie di suddivisione

| Strategia | Comportamento |
|---|---|
| **Per cartella** (`per_folder`) | Ogni sottocartella produce un montaggio |
| **Divisione per durata** (`duration_split`) | Accumula clip in ordine fino a raggiungere ~30 minuti di sorgente, poi divide in montaggi multipli |

La divisione per durata è utile quando hai una cartella molto lunga (es. 3 ore di guida) e vuoi più montaggi da 60s invece di uno solo.

### 4.4 Opzioni batch

| Opzione | Descrizione |
|---|---|
| **Min. sorgente per batch** | Minuti di video sorgente prima di creare un nuovo montaggio (solo `duration_split`, default 30 min) |
| **Ricorsivo** | Cerca video anche nelle sottocartelle delle sottocartelle |

Le altre opzioni (risoluzione, transizione, GPU, worker, musica, oscura targhe) sono identiche al tab Montaggio singolo.

### 4.5 Dry run

Prima di lanciare un batch lungo, usa **"Dry run"** per vedere quanti montaggi verranno generati, senza elaborare nulla:

```
Output previsti:
  OK Cannakale_montaggio.mp4  (60s, 26 clip)
  OK Goreme_montaggio.mp4  (60s, 30 clip)
```

### 4.6 Esecuzione

Clicca **"Esegui batch"**. Ogni montaggio viene processato in sequenza. Il log mostra lo stato di ciascuno.

---

## 5. Tab Esporta social

Converte un video finito per la pubblicazione su social (Instagram Reels, YouTube Shorts, TikTok).

### 5.1 Selezione

- Scegli un video dalla lista (dalla cartella selezionata)
- Cliccalo per vederlo in anteprima

### 5.2 Opzioni

| Opzione | Descrizione |
|---|---|
| **Formato** | **Orizzontale 16:9** (nativo, 1920×1080) · **Verticale 9:16** (Reels/Shorts, 1080×1920, zoom e crop centrale) · **Quadrato 1:1** (feed, 1080×1080, crop laterale) |
| **Nome output** | Personalizza il nome file (default: `export.mp4`) |

> Nota sul 9:16: il crop centrale dal 16:9 tiene circa 1/3 del quadro (perdi i 2/3 laterali). Il 1:1 tiene circa il 56% e il 16:9 nativo nulla — scegli in base a quanto conta l'inquadratura.

### 5.3 Conversione

Specifiche di esportazione:

- Codec: H.264 (libx264)
- Risoluzione: 1920×1080 (orizzontale), 1080×1920 (verticale) o 1080×1080 (quadrato)
- Framerate: 30 fps
- Qualità: CRF 28
- Audio: AAC 192 kbps
- Faststart: abilitato (streaming ottimizzato)

Clicca **"Esporta social"**. L'output viene salvato in `autoclip/exported/`.

---

## 6. Importa da GoPro

Il pulsante **"Importa"** nella toolbar copia i clip dalla GoPro con due modalità: **USB** o **Wi-Fi**.

> **HERO12+:** le GoPro recenti (HERO12 e successive) si collegano via USB solo in **MTP**, non come unità disco. AutoClip le supporta nativamente in **6.2** (copia veloce via API MTP). Un **lettore di schede SD** resta il metodo più rapido (il PC vede la scheda come unità disco).

### 6.1 Import Wi-Fi

1. Scollega il cavo USB
2. Sulla GoPro: accendi la fotocamera e attiva il **Wi-Fi** (menu Connections / tasto Wi-Fi)
3. Sul PC: connettiti alla rete della GoPro (nome **GPxxxxx**, password sullo schermo della fotocamera)
4. In AutoClip: **"Importa" → "Da GoPro — Wi-Fi"**
5. Clicca **"Cerca GoPro (Wi-Fi)"** — appare la lista dei clip con dimensione
6. **Seleziona** i clip (Ctrl+click), poi **"Avvia import"**

Velocità indicativa: 5-10 MB/s (un clip da 5GB: 10-15 min). L'anteprima video non è disponibile in modalità Wi-Fi.

### 6.2 Import USB (MTP e lettore SD)

1. Collega la GoPro via USB (accendi la fotocamera) **oppure** inserisci la **scheda SD** in un lettore
2. Clicca **"Importa" → "Da GoPro — USB"** nella toolbar
3. Scegli la **cartella di destinazione** (default: l'ultima usata)
4. Clicca **"Cerca GoPro (USB)"**: l'app cerca prima le unità disco (lettore SD / GoPro in modalità MSC), poi i dispositivi **MTP** (HERO12+); mostra tutti i clip con dimensione
5. Spunta **"Raggruppa per giorno"** se vuoi clip organizzati in sottocartelle per data di registrazione (la lista mostra un'intestazione per giorno con numero di clip e GB)
6. **Seleziona** i clip da importare (Ctrl+click per più file); clicca un clip per **vederlo in anteprima** (da unità disco è immediato; via MTP il clip viene prima scaricato in una cartella temporanea, con percentuale — poi la riproduzione usa la copia in cache)
7. Clicca **"Avvia import"**: i file vengono copiati in una sottocartella `GOPRO_YYYYMMDD_HHMM` (data/ora dell'import) — con raggruppamento attivo, dentro c'è una sottocartella per giorno — con barra di progresso e velocità
8. A fine copia, **"Apri in Montaggio singolo"** carica direttamente la cartella importata; con raggruppamento attivo il pulsante diventa **"Apri in Batch"** (montaggio per ogni giorno)

### 6.3 Dettagli

- I file **non vengono modificati**: conservano data di registrazione e metadati originali (l'ordinamento per data di registrazione continua a funzionare)
- Se un file esiste già nella destinazione viene **saltato** (spunta "Sovrascrivi" per sostituirlo)
- **Annulla** interrompe la copia (in Wi-Fi: al termine del download corrente; via MTP il file parziale viene rimosso)
- La destinazione ricorda l'ultima cartella usata
- **Nota MTP:** la scansione dei clip sulla GoPro può richiedere ~1 minuto (la fotocamera impiega a elencare i file); la copia è poi veloce (~20-30 MB/s)

---

## 7. Suffisso `_keep` per file preferiti

Se un clip è interessante ma ha qualità tecnica bassa (es. girato in interni, scarsa illuminazione), puoi **forzarne l'inclusione** aggiungendo il suffisso `_keep` al nome del file:

```
GX010198.MP4        → valutato normalmente
GX010198_keep.MP4   → riceve +0.25 di bonus al punteggio
```

### Come usarlo

1. Vai nella cartella del clip
2. Rinomina il file aggiungendo `_keep` prima dell'estensione
3. Avvia il montaggio — il programma rileverà automaticamente il suffisso

Puoi configurare suffissi e bonus in `config.default.yaml`:

```yaml
scoring:
  preferred_suffixes:
    _keep: 0.25
    _star: 0.30     # esempio: bonus più alto
```

---

## 8. Accelerazione GPU

### Requisiti

- GPU NVIDIA con NVENC (GTX 900 o superiore)
- Driver NVIDIA ≥ 596.49 (verifica con `nvidia-smi`)
- Spunta **"Accelerazione GPU (NVENC)"** nell'interfaccia

### Differenze CPU vs GPU

| Aspetto | CPU (libx264) | GPU (NVENC) |
|---|---|---|
| Velocità di codifica | 1-2x | 5-10x |
| Qualità a parità di bitrate | Migliore | Leggermente inferiore |
| B-frame | Disabilitati (`bframes=0`) | Disabilitati (`-bf 0`) |
| Consumo CPU | Alto | Basso |

**Nota**: la GPU con `-bf 0` produce output identico alla CPU in termini di PTS/timestamp, senza tremolii ai boundary dei segmenti.

---

## 9. Configurazione avanzata

Il file `config.default.yaml` permette di personalizzare ogni aspetto.

### Esempio completo

```yaml
duration: 120
output: montage.mp4
resolution: 1920x1080
fps: 30
transition: crossfade
transition_duration: 0.5
sort_order: filename
gpu: false
workers: 0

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
  enabled: false
  strategy: per_folder
  max_duration_per_output: 600
  min_source_minutes: 30.0
  keep_folder_structure: true
  output_suffix: montaggio
  dry_run: false
  recursive: false
```

### Parametri principali

| Parametro | Default | Note |
|---|---|---|
| `duration` | 120 | Durata target del montaggio in secondi |
| `resolution` | null | `null` = risoluzione originale, o "1920x1080" |
| `transition` | cut | "cut" o "crossfade" |
| `transition_duration` | 0.5 | Durata della dissolvenza (solo crossfade) |
| `scoring.weights.*` | vedi sopra | Pesi per le metriche di qualità |
| `scoring.min_score` | 0.3 | Soglia minima: segmenti sotto vengono ignorati |
| `segment.min_duration` | 2.0 | Durata minima di ogni segmento selezionato |
| `segment.max_duration` | 15.0 | Durata massima di ogni segmento |
| `audio.music_volume` | 0.3 | Volume della musica rispetto all'originale (0.0-1.0) |
| `audio.normalize` | true | Normalizzazione loudness a -14 LUFS |
| `batch.min_source_minutes` | 30.0 | Minuti di sorgente prima di dividere in batch multipli |
| `blur.enabled` | false | Oscura le targhe con bike-plate-blur |
| `blur.tool_dir` | null | Cartella di bike-plate-blur (`blur_plates.py` + venv) |

---

## 10. CLI

Tutte le funzionalità sono disponibili anche da riga di comando.

### Montaggio singolo

```powershell
# Montaggio base
py -3.12 -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60

# Con musica, volume e crossfade
py -3.12 -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
    --transition crossfade --music sottofondo.mp3 --music-volume 30

# Con GPU e risoluzione 4K
py -3.12 -m autoclip make -i cartella_clip -o output/ultra.mp4 -d 120 `
    --resolution 3840x2160 --gpu

# Oscura targhe (cartella di bike-plate-blur)
py -3.12 -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
    --blur --blur-dir C:\OpenCode\bike-plate-blur

# Bonus empirico per pezzi con altre moto
py -3.12 -m autoclip make -i cartella_clip -o output/montaggio.mp4 -d 60 `
    --traffic-hint

# Multipli input
py -3.12 -m autoclip make -i clip1.MP4 -i clip2.MP4 -o output/zoom.mp4 -d 30

# Usando file di config personalizzato
py -3.12 -m autoclip make -i cartella -o montaggio.mp4 -d 60 -c mio_config.yaml
```

### Batch

```powershell
# Base
py -3.12 -m autoclip batch -i CartellaRadice -o output/montaggi/ -d 180

# Cartelle specifiche (invece di tutte)
py -3.12 -m autoclip batch -i "CartellaRadice\Goreme" -i "CartellaRadice\Cappadocia" -d 120

# Divisione per durata
py -3.12 -m autoclip batch -i CartellaRadice -d 60 --strategy duration_split

# Solo preview senza eseguire
py -3.12 -m autoclip batch -i CartellaRadice --dry-run -d 60

# Ricorsivo
py -3.12 -m autoclip batch -i CartellaRadice -d 120 --recursive
```

### Altri comandi

```powershell
# Analisi e punteggi
py -3.12 -m autoclip analyze -i cartella_clip

# Assemblare da timeline salvata
py -3.12 -m autoclip assemble -t output/montaggio_20260101_120000.timeline.json
```

---

## 11. Risoluzione problemi

### L'output è tremolante / ha micro-stut

**Causa**: GPU NVENC con B-frame abilitati (solo versioni precedenti).
**Soluzione**: usa l'ultima versione — il `-bf 0` disabilita i B-frame. Se usi CPU, non si presenta.

### Errore "Unrecognized option 'vsync'"

**Causa**: versione di FFmpeg recente (≥ N-125752) che ha rimosso `-vsync`.
**Soluzione**: aggiorna AutoClip all'ultima versione che usa `-fps_mode cfr`.

### FFmpeg non trovato

**Causa**: il percorso `C:\ffmpeg\bin\ffmpeg.EXE` non esiste.
**Soluzione**: modifica `autoclip/utils/ffmpeg.py` col percorso corretto di ffmpeg e ffprobe.

### Segmento scartato (video che non vedo nel montaggio)

**Possibili cause**:
- Punteggio troppo basso: verifica con `analyze` le metriche
- File non supportato: estensioni valide: .mp4, .mov, .avi, .mkv, .mts, .m2ts
- Clip troppo corto: durata minima 2 secondi

**Soluzione**: rinomina il file con `_keep` per forzare l'inclusione.

### Oscura targhe: "Manca blur_plates.py" / "Manca il venv"

**Causa**: la cartella scelta non è la root di bike-plate-blur, oppure il venv non è stato creato.
**Soluzione**: seleziona la cartella che contiene `blur_plates.py` e `venv\Scripts\python.exe` (dopo `python -m venv venv` e `pip install` in quel repo).

### L'analisi dura troppo

- Usa GPU (`--gpu`) per velocizzare la codifica
- Riduci il numero di worker (ma aumenta il tempo)
- Clip più corti vengono analizzati più velocemente

### Errore di memoria

Clip 4K H.265 10-bit consumano molta RAM. Se vedi errori di memoria:
- Riduci il numero di worker a 1
- Usa clip più corti o riduci la risoluzione di analisi
- Chiudi altri programmi pesanti

---

*AutoClip — Automatic Video Montage Generator*
*Documentazione generata il 30/07/2026*
