# Pacchetto `autoclip`

```
pipeline: ingest → analyze → select → segment → assemble
```

## Moduli

| Modulo | Ruolo |
|---|---|
| `cli.py` | Click: `make`, `analyze`, `assemble`, `batch` |
| `gui.py` | PyQt6: Montaggio singolo, Batch, Esporta social, F1, import GoPro |
| `pipeline.py` | Pipeline su una cartella |
| `pipeline_batch.py` | Itera sottocartelle / split e lancia la pipeline |
| `config.py` | Pydantic v2 + YAML (`config.default.yaml`) |
| `models.py` | `Timeline`, `SourceClip`, `Segment`, `Montage`, `BatchJob`, `BatchReport` |
| `utils/ffmpeg.py` | Path ffmpeg/ffprobe (bundled, PATH, `C:\ffmpeg\bin`) |

## Sottopacchetti

| Cartella | Contenuto |
|---|---|
| `ingest/` | Metadati ffprobe (`reader.py`), import GoPro (`gopro_mtp.py`) |
| `analyze/` | Frame (`analyzer.py`), 6+1 metriche (`quality.py`), punteggio (`scorer.py`), scene (`scenes.py`) |
| `select/` | Top-n / coverage + ordine (`strategy.py`) |
| `segment/` | Tagli ffmpeg (`cutter.py`) |
| `assemble/` | Concat/xfade + musica (`renderer.py`); blur targhe (`blur.py`) |
| `batch/` | Cartelle (`discovery.py`), `per_folder` / `duration_split` (`splitter.py`) |

## Convenzioni

- Pydantic v2: `model_dump()`
- ffmpeg/ffprobe solo tramite `autoclip.utils.ffmpeg`
- Pesi: colorfulness 0.25, motion_interest 0.25, temporal_variation 0.20, sharpness 0.15, exposure 0.10, stability 0.05; `traffic_hint` +0.10 se `--traffic-hint` / checkbox UI
- GUI lancia la CLI come subprocess: `python -m autoclip make|batch`
