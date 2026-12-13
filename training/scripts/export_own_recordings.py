"""Exports the user recordings added to the dataset from the app, so they can be scored like the test split.

Each clip's audio is decoded to 16 kHz mono WAV and written with a manifest in the same format as
data/splits/*/manifest.csv. Their transcripts are the users' saved corrections (human-checked).

Usage (from training/):
    python scripts/export_own_recordings.py
    python scripts/evaluate.py --model tiny --force-language --manifest data/own_recordings/manifest.csv --name own-tiny
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from gridfs import GridFSBucket
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))
from src.config import settings  # noqa: E402
from src.db.mongo import DATASET_AUDIO_BUCKET, DATASET_COLLECTION  # noqa: E402
from src.services.dataset_service import OWN_RECORDINGS_SOURCE  # noqa: E402

OUT = ROOT / "data" / "own_recordings"
SAMPLE_RATE = 16_000


def main() -> None:
    database = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)[settings.MONGODB_DB_NAME]
    bucket = GridFSBucket(database, bucket_name=DATASET_AUDIO_BUCKET)
    clips = list(database[DATASET_COLLECTION].find({"source": OWN_RECORDINGS_SOURCE}))
    if not clips:
        raise SystemExit("No own recordings in the dataset yet. Add some with 'Add to dataset' in the app.")

    rows = []
    for clip in clips:
        audio = bucket.open_download_stream(clip["audio_file_id"]).read()
        decoded = subprocess.run(
            [settings.FFMPEG_BINARY, "-hide_banner", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-"],
            input=audio, capture_output=True,
        )
        if decoded.returncode != 0 or not decoded.stdout:
            print(f"skipped {clip['file_name']}: audio could not be decoded")
            continue
        pcm = np.frombuffer(decoded.stdout, np.int16)
        path = OUT / "audio" / f"{clip['_id']}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(path, pcm, SAMPLE_RATE, subtype="PCM_16")
        rows.append({
            "audio_path": path.relative_to(ROOT).as_posix(),
            "transcript": clip["transcript"],
            "training_text": clip["training_text"],
            "transcript_normalised": clip["transcript_normalised"],
            "language_pair": clip["language_pair"],
            "source": clip["source"],
            "speaker_id": clip["speaker_id"],
            "duration": round(len(pcm) / SAMPLE_RATE, 3),
            "licence": clip["licence"],
            "is_code_mixed": clip.get("is_code_mixed"),
            "original_id": clip["original_id"],
            "model_transcript": clip.get("model_transcript"),
        })

    manifest = pd.DataFrame(rows)
    manifest.to_csv(OUT / "manifest.csv", index=False, encoding="utf-8")
    print(f"exported {len(manifest)} clips to {OUT / 'manifest.csv'}")
    print(manifest.groupby("language_pair").duration.agg(clips="count", seconds="sum").to_string())


if __name__ == "__main__":
    main()
