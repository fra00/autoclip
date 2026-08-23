#!/usr/bin/env python3
"""
Prototipo VLM — estrae frame da video a intervallo regolare,
li invia a LM Studio per classificazione semantica,
e salva i risultati per confronto con le metriche qualità attuali.

Usage:
    python tests/test_vlm.py -i <cartella> [--interval 30] [--url http://localhost:1234]
    python tests/test_vlm.py -i <cartella> --dry-run
    python tests/test_vlm.py --show <vlm_results.json>
"""

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

try:
    import requests
except ImportError:
    print("Serve 'requests': pip install requests")
    sys.exit(1)

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts", ".mpg", ".mpeg"}
FRAME_DIR = Path(__file__).parent.parent / "output" / "vlm_cache"
VLM_MODEL = "google/gemma-4-e4b"  # lascia vuoto = usa il modello caricato in LM Studio
LM_API_KEY = os.environ.get("LM_API_KEY", "")


def find_videos(path: str) -> list[str]:
    p = Path(path)
    if p.is_file():
        return [str(p)] if p.suffix.lower() in VIDEO_EXTS else []
    return sorted(
        str(f) for f in p.iterdir()
        if f.suffix.lower() in VIDEO_EXTS and f.is_file()
    )


def extract_frame(video: str, timestamp: float, cache_dir: Path) -> str | None:
    name = f"{Path(video).stem}_{timestamp:.0f}s.jpg"
    out = cache_dir / name
    if out.exists():
        return str(out)
    cmd = [
        "C:\\ffmpeg\\bin\\ffmpeg.EXE", "-y",
        "-ss", f"{timestamp:.1f}",
        "-i", video,
        "-vframes", "1",
        "-q:v", "3",
        "-f", "image2",
        str(out),
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True)
        return str(out) if out.exists() else None
    except Exception:
        return None


def image_to_b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def call_vlm(url: str, image_b64: str, api_key: str = "") -> dict | None:
    headers = {"Content-Type": "application/json"}
    key = api_key or LM_API_KEY
    if key:
        headers["Authorization"] = f"Bearer {key}"
    payload = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Sei un esperto di video di viaggio in moto. "
                            "Analizza questa immagine da action-cam.\n\n"
                            "Restituisci i dati in questo formato esatto, "
                            "una riga per campo, senza testo aggiuntivo:\n"
                            "scene_type: <tipo> (montagna/citta/mare/strada/curva/tramonto/"
                            "tunnel/parcheggio/foresta/altro)\n"
                            "interest: <1-5>\n"
                            "description: <max 10 parole>\n"
                            "[_END_]"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_b64}",
                        },
                    },
                ],
            }
        ],
        "max_tokens": 2048,
        "temperature": 0.1,
    }
    # disabilita reasoning per modelli che lo supportano (Gemma 4)
    payload["reasoning"] = False
    if VLM_MODEL:
        payload["model"] = VLM_MODEL
    try:
        r = requests.post(f"{url}/v1/chat/completions", json=payload, headers=headers)
        r.raise_for_status()
        msg = r.json()["choices"][0]["message"]
        text = (msg.get("content") or msg.get("reasoning_content") or "").strip()
        # estrai sezione prima di [_END_]
        if "[_END_]" in text:
            text = text.split("[_END_]")[0].strip()
        result: dict[str, object] = {"scene_type": "errore", "interest": 0, "description": ""}
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("scene_type:"):
                result["scene_type"] = line.split(":", 1)[1].strip()
            elif line.startswith("interest:"):
                try:
                    result["interest"] = int(line.split(":", 1)[1].strip())
                except ValueError:
                    result["interest"] = 0
            elif line.startswith("description:"):
                result["description"] = line.split(":", 1)[1].strip()
        return result
    except Exception as e:
        return {"error": str(e), "scene_type": "errore", "interest": 0, "description": ""}


def scan_folder(folder: str, interval: float, url: str, dry_run: bool, api_key: str = "") -> list[dict]:
    videos = find_videos(folder)
    if not videos:
        print("Nessun video trovato.")
        return []

    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    total_frames = 0

    print(f"\nVideo trovati: {len(videos)}")
    print(f"Intervallo: {interval}s")
    print(f"{'='*60}\n")

    for v in videos:
        name = Path(v).name
        t_vid0 = time.time()
        print(f"[{name}]")

        cmd_dur = [
            "C:\\ffmpeg\\bin\\ffprobe.EXE", "-v", "quiet",
            "-show_entries", "format=duration",
            "-of", "csv=p=0", v,
        ]
        try:
            r = subprocess.run(cmd_dur, capture_output=True, text=True)
            duration = float(r.stdout.strip())
        except Exception:
            print("  ERRORE: impossibile leggere durata")
            continue

        dur_ffprobe = time.time() - t_vid0

        timestamps = []
        t = 0.0
        while t < duration:
            timestamps.append(t)
            t += interval

        print(f"  Durata: {duration:.0f}s, Frame VLM: {len(timestamps)}")

        for ts in timestamps:
            total_frames += 1

            t_extract0 = time.time()
            cache_path = extract_frame(v, ts, FRAME_DIR)
            t_extract = time.time() - t_extract0
            if not cache_path:
                print(f"    {ts:.0f}s -> ERRORE estrazione frame (⏱extract={t_extract:.1f}s)")
                continue

            if dry_run:
                result = {
                    "video": name,
                    "timestamp": round(ts, 1),
                    "scene_type": "dry-run",
                    "interest": 0,
                    "description": "(dry-run, no chiamata VLM)",
                }
            else:
                print(f"    {ts:.0f}s -> VLM in corso...", end=" ", flush=True)
                t0 = time.time()
                b64 = image_to_b64(cache_path)
                t_b64 = time.time() - t0
                resp = call_vlm(url, b64, api_key)
                t_vlm = time.time() - t0 - t_b64
                t_tot = time.time() - t0
                scene = resp.get("scene_type", "errore")
                interest = resp.get("interest", 0)
                desc = resp.get("description", str(resp.get("error", "")))
                print(f"{scene} (interest={interest}; ⏱ext={t_extract:.1f}s +b64={t_b64:.1f}s +vlm={t_vlm:.1f}s =tot={t_tot:.1f}s)")

                result = {
                    "video": name,
                    "timestamp": round(ts, 1),
                    "scene_type": scene,
                    "interest": interest,
                    "description": desc,
                    "elapsed": round(t_tot, 1),
                    "t_extract": round(t_extract, 2),
                    "t_b64": round(t_b64, 2),
                    "t_vlm": round(t_vlm, 2),
                }
            results.append(result)

        t_video_tot = time.time() - t_vid0
        print(f"  --- Video completato in {t_video_tot:.1f}s ---\n")

    summary = {
        "folder": folder,
        "interval": interval,
        "total_frames": total_frames,
        "lm_studio_url": url,
        "timestamp": datetime.now().isoformat(),
        "results": results,
    }
    return summary


def show_results(json_path: str):
    with open(json_path) as f:
        data = json.load(f)
    print(f"\nRisultati VLM: {data['folder']}")
    print(f"Intervallo: {data['interval']}s, Frame: {data['total_frames']}")
    print(f"{'='*60}\n")
    print(f"{'Video':30s} {'T(s)':>6s} {'Scene':14s} {'Int':>4s} {'Extr':>5s} {'B64':>5s} {'VLM':>5s} {'Tot':>5s} {'Desc'}")
    print("-" * 110)
    for r in data["results"]:
        extr = f"{r.get('t_extract',''):.1f}" if "t_extract" in r else ""
        b64 = f"{r.get('t_b64',''):.1f}" if "t_b64" in r else ""
        vlm = f"{r.get('t_vlm',''):.1f}" if "t_vlm" in r else ""
        tot = f"{r.get('elapsed',''):.1f}" if "elapsed" in r else ""
        print(f"{r['video']:30s} {r['timestamp']:6.0f} {r['scene_type']:14s} {r['interest']:4d} {extr:>5s} {b64:>5s} {vlm:>5s} {tot:>5s} {r.get('description','')}")
    print()
    scenes = {}
    for r in data["results"]:
        s = r["scene_type"]
        scenes[s] = scenes.get(s, 0) + 1
    print("Distribuzione scene:")
    for s, c in sorted(scenes.items(), key=lambda x: -x[1]):
        print(f"  {s}: {c}")


def main():
    parser = argparse.ArgumentParser(description="Prototipo VLM per classificazione scene")
    parser.add_argument("-i", "--input", help="Cartella con video")
    parser.add_argument("--interval", type=float, default=30.0, help="Intervallo tra frame (sec)")
    parser.add_argument("--url", default="http://localhost:1234", help="URL LM Studio")
    parser.add_argument("--api-key", help="API key LM Studio (default: $LM_API_KEY)")
    parser.add_argument("--dry-run", action="store_true", help="Solo estrazione frame, nessuna chiamata VLM")
    parser.add_argument("--show", help="Mostra risultati da file JSON esistente")
    args = parser.parse_args()

    if args.show:
        show_results(args.show)
        return

    if not args.input:
        parser.print_help()
        return

    t_start = time.time()
    api_key = args.api_key or LM_API_KEY
    summary = scan_folder(args.input, args.interval, args.url, args.dry_run, api_key)
    t_scan = time.time() - t_start
    print(f"\n{'='*60}")
    print(f"Tempo totale analisi: {t_scan:.1f}s ({t_scan/60:.1f} min)")
    out_path = Path(__file__).parent.parent / "output" / f"vlm_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out_path.parent.mkdir(exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"Salvato: {out_path}")
    show_results(str(out_path))


if __name__ == "__main__":
    main()
