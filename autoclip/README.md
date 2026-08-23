# Pacchetto `autoclip`

Il cuore dell'applicazione. Ogni sottopacchetto copre una fase della pipeline.

```
pipeline: ingest → analyze → select → segment → assemble
```

## Moduli principali

| Modulo | Ruolo |
|---|---|
| `cli.py` | CLI Click: comandi `make`, `analyze`, `assemble`, `batch` |
| `gui.py` | Interfaccia desktop PyQt6 (Montaggio singolo, Batch, Esporta social, guida integrata) |
| `pipeline.py` | Orchestratore della pipeline completa per una cartella |
| `pipeline_batch.py` | Orchestratore batch: itera le sottocartelle e lancia la pipeline per ognuna |
| `config.py` | Modello di configurazione Pydantic v2 + caricatore YAML (con BatchConfig) |
| `models.py` | Modelli dati: `Timeline`, `SourceClip`, `Segment`, `Montage`, `BatchJob`, `BatchReport` |
| `utils/ffmpeg.py` | Risoluzione del percorso di ffmpeg/ffprobe (cartella bundled, PATH, path comuni) + helper di esecuzione |

## Sottopacchetti

| Cartella | Contenuto |
|---|---|
| `ingest/` | Estrazione metadati via ffprobe (`reader.py`) |
| `analyze/` | Estrazione frame via pipe ffmpeg (`analyzer.py`), 5 metriche OpenCV (`quality.py`), punteggio pesato normalizzato (`scorer.py`), rilevamento scene con timeout fallback (`scenes.py`) |
| `select/` | Strategie di selezione top-n e coverage + riordino cronologico (`strategy.py`) |
| `segment/` | Estrazione segmenti via ffmpeg (`cutter.py`) — parametri NVENC senza B-frame per evitare stutter |
| `assemble/` | Render finale: concat/xfade + overlay audio (`renderer.py`); blur targhe via subprocess (`blur.py`) |
| `batch/` | Scansione cartelle (`discovery.py`) e logica smart split in base alla densità dei clip (`splitter.py`) |

## Convenzioni

- Pydantic v2: `model_dump()` (non `.dict()`)
- Tutte le chiamate ffmpeg/ffprobe passano da `autoclip.utils.ffmpeg`
- Pesatura scoring: colorfulness 0.25, motion_interest 0.25, temporal_variation 0.20, sharpness 0.15, exposure 0.10, stability 0.05
  (opzionale: traffic_hint +0.10 se attivato in UI / `--traffic-hint`)
- Esecuzione CLI come subprocess dalla GUI: vedi `_cli_cmd()` in `gui.py` (gestisce anche la modalità frozen/PyInstaller)
