"""Fetch a small Tanglish audio sample and create Whisper pseudo-transcripts for review.

Run from training/ after Hugging Face access has been approved and configured:
    hf auth login
    python scripts/fetch_zhagaram_tanglish.py --limit 500 --model small

Outputs stay under data/review/ and are excluded from training until each row is reviewed.
"""

import argparse
import csv
import filecmp
import hashlib
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))
from src.services.tamil_romanisation import romanise  # type: ignore[reportMissingImports]  # noqa: E402

DATASET_ID = "zhagaramlabs/tamil-conversational-speech"
SOURCE = "zhagaramlabs_tamil_tanglish"
LICENCE = "zhagaram-labs-gated-research-and-commercial"
SAMPLE_RATE = 16_000
REVIEW_DIR = ROOT / "data" / "review" / SOURCE
REVIEW_MANIFEST = REVIEW_DIR / "manifest.csv"
PREPARED_DIR = ROOT / "data" / "prepared" / SOURCE
PREPARED_MANIFEST = PREPARED_DIR / "manifest.csv"
APP_PROMPT = "Machan, naan office la irukken, I'll call you back. Enna panra?"
MANIFEST_FIELDS = [
    "audio_path",
    "transcript",
    "training_text",
    "transcript_normalised",
    "language_pair",
    "source",
    "speaker_id",
    "duration",
    "licence",
    "is_code_mixed",
    "original_id",
    "review_status",
    "label_method",
    "label_model",
    "tanglish_score",
    "acoustic_ta_prob",
    "acoustic_en_prob",
]
REQUIRED_FEATURES = {
    "audio",
    "segment_id",
    "conversation_id",
    "language_style",
    "tanglish_score",
}


def normalise(text: str) -> str:
    text = re.sub(r"[^\w\s'஀-௿]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def segment_filename(segment_id: str) -> str:
    return f"{hashlib.sha256(segment_id.encode('utf-8')).hexdigest()[:24]}.wav"


def decode_audio(sample: dict) -> tuple[np.ndarray, float]:
    audio = sample["audio"]
    if not isinstance(audio, dict) or audio.get("array") is None:
        raise ValueError("audio feature did not contain a decoded waveform")

    sample_rate = int(audio["sampling_rate"])
    if sample_rate != SAMPLE_RATE:
        raise RuntimeError(f"expected {SAMPLE_RATE} Hz audio, received {sample_rate} Hz")

    waveform = np.asarray(audio["array"])
    if waveform.ndim == 2:
        waveform = waveform.mean(axis=1)
    if waveform.ndim != 1 or waveform.size == 0:
        raise ValueError("audio feature is empty or has an unsupported shape")
    if np.issubdtype(waveform.dtype, np.integer):
        waveform = waveform.astype(np.float32) / float(np.iinfo(waveform.dtype).max)
    else:
        waveform = waveform.astype(np.float32, copy=False)
    if not np.isfinite(waveform).all():
        raise ValueError("audio feature contains non-finite samples")
    if np.max(np.abs(waveform)) > 1.01:
        raise ValueError("audio samples are outside the expected normalized range")

    return waveform, len(waveform) / SAMPLE_RATE


def load_stream(shuffle_buffer: int):
    try:
        from datasets import load_dataset
        from huggingface_hub import get_token
        from huggingface_hub.errors import HfHubHTTPError
    except ImportError as error:
        raise SystemExit("Install training dependencies with: pip install -r requirements.txt") from error

    if not get_token():
        raise SystemExit("Hugging Face login is missing. Run `hf auth login` and retry.")

    try:
        dataset = load_dataset(DATASET_ID, "tanglish", split="train", streaming=True, token=True)
    except HfHubHTTPError as error:
        raise SystemExit(
            "Hugging Face denied access. Confirm the account is whitelisted for this gated dataset "
            "and that `hf auth login` used that account."
        ) from error

    features = dataset.features
    if features is not None:
        missing = REQUIRED_FEATURES.difference(features)
        if missing:
            raise SystemExit(f"Unexpected dataset schema; missing fields: {', '.join(sorted(missing))}")
    return dataset.shuffle(seed=13, buffer_size=shuffle_buffer)


def read_manifest(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SystemExit(f"Manifest has no header: {path}")
        return list(reader), list(reader.fieldnames)


def fetch(args: argparse.Namespace) -> None:
    if args.limit < 1:
        raise SystemExit("--limit must be greater than zero")
    if args.shuffle_buffer < 1:
        raise SystemExit("--shuffle-buffer must be greater than zero")
    if REVIEW_MANIFEST.exists() and not args.resume:
        raise SystemExit(f"{REVIEW_MANIFEST} already exists; use --resume to continue it.")
    if REVIEW_DIR.exists() and any(REVIEW_DIR.iterdir()) and not args.resume and not REVIEW_MANIFEST.exists():
        raise SystemExit(f"{REVIEW_DIR} is not empty; inspect it or use --resume.")

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    existing_rows: list[dict[str, str]] = []
    if REVIEW_MANIFEST.exists():
        existing_rows, fieldnames = read_manifest(REVIEW_MANIFEST)
        if fieldnames != MANIFEST_FIELDS:
            raise SystemExit(f"Unexpected manifest format in {REVIEW_MANIFEST}; refusing to append.")
    existing_ids = {row["original_id"] for row in existing_rows}
    if len(existing_rows) >= args.limit:
        print(f"Already have {len(existing_rows)} review candidates in {REVIEW_MANIFEST}")
        return

    stream = load_stream(args.shuffle_buffer)
    import whisper

    model = whisper.load_model(args.model)
    written = len(existing_rows)
    skipped = {"invalid_audio": 0, "out_of_range": 0, "non_tanglish": 0, "empty_transcript": 0}
    new_manifest = not REVIEW_MANIFEST.exists()

    with REVIEW_MANIFEST.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
        if new_manifest:
            writer.writeheader()
            handle.flush()

        for sample in stream:
            if written >= args.limit:
                break

            segment_id = str(sample.get("segment_id", "")).strip()
            if not segment_id or segment_id in existing_ids:
                continue
            if str(sample.get("language_style", "")).lower() != "tanglish":
                skipped["non_tanglish"] += 1
                continue

            try:
                waveform, duration = decode_audio(sample)
            except ValueError as error:
                print(f"Skipping {segment_id}: {error}")
                skipped["invalid_audio"] += 1
                continue
            if not 1.0 <= duration <= 30.0:
                skipped["out_of_range"] += 1
                continue

            result = model.transcribe(
                waveform,
                task="transcribe",
                language="ta",
                initial_prompt=APP_PROMPT,
                fp16=model.device.type == "cuda",
                temperature=0.0,
                best_of=1,
                beam_size=1,
                condition_on_previous_text=False,
            )
            transcript = str(result["text"]).strip()
            if not transcript:
                skipped["empty_transcript"] += 1
                continue

            training_text = romanise(transcript)
            filename = segment_filename(segment_id)
            audio_path = REVIEW_DIR / "audio" / filename
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(audio_path, waveform, SAMPLE_RATE, subtype="PCM_16")

            conversation_id = str(sample["conversation_id"])
            writer.writerow(
                {
                    "audio_path": audio_path.relative_to(ROOT).as_posix(),
                    "transcript": transcript,
                    "training_text": training_text,
                    "transcript_normalised": normalise(training_text),
                    "language_pair": "tamil_english",
                    "source": SOURCE,
                    "speaker_id": conversation_id,
                    "duration": round(duration, 3),
                    "licence": LICENCE,
                    "is_code_mixed": True,
                    "original_id": segment_id,
                    "review_status": "pending",
                    "label_method": "whisper_pseudo",
                    "label_model": args.model,
                    "tanglish_score": sample.get("tanglish_score"),
                    "acoustic_ta_prob": sample.get("acoustic_ta_prob"),
                    "acoustic_en_prob": sample.get("acoustic_en_prob"),
                }
            )
            handle.flush()
            existing_ids.add(segment_id)
            written += 1
            if written % 25 == 0:
                print(f"{written}/{args.limit} pseudo-transcripts created", flush=True)

    print(f"Created {written} review candidates at {REVIEW_MANIFEST}")
    print(f"Skipped: {skipped}")
    print("All labels are pending manual review and are excluded from training.")


def promote_reviewed() -> None:
    if not REVIEW_MANIFEST.exists():
        raise SystemExit(f"No review manifest found at {REVIEW_MANIFEST}")
    review_rows, fields = read_manifest(REVIEW_MANIFEST)
    if "review_status" not in fields:
        raise SystemExit("Review manifest is missing the review_status column.")

    approved = [row for row in review_rows if row.get("review_status", "").strip().lower() == "approved"]
    if not approved:
        print("No rows are marked approved; nothing to promote.")
        return

    existing_rows: list[dict[str, str]] = []
    if PREPARED_MANIFEST.exists():
        existing_rows, prepared_fields = read_manifest(PREPARED_MANIFEST)
        if prepared_fields != MANIFEST_FIELDS:
            raise SystemExit(f"Unexpected manifest format in {PREPARED_MANIFEST}; refusing to merge.")
    existing_ids = {row["original_id"] for row in existing_rows}
    review_audio_root = REVIEW_DIR.resolve()
    prepared_audio_dir = PREPARED_DIR / "audio"
    prepared_audio_dir.mkdir(parents=True, exist_ok=True)

    promoted: list[dict[str, str]] = []
    for row in approved:
        original_id = row["original_id"]
        if original_id in existing_ids:
            continue
        if not row.get("transcript", "").strip() or not row.get("training_text", "").strip():
            raise SystemExit(f"Approved row {original_id} has an empty transcript or training_text.")

        source_audio = (ROOT / row["audio_path"]).resolve()
        try:
            source_audio.relative_to(review_audio_root)
        except ValueError as error:
            raise SystemExit(f"Review audio path escapes the review folder for {original_id}.") from error
        if not source_audio.is_file():
            raise SystemExit(f"Review audio is missing for {original_id}: {source_audio}")

        destination = prepared_audio_dir / segment_filename(original_id)
        if destination.exists():
            if not filecmp.cmp(source_audio, destination, shallow=False):
                raise FileExistsError(f"Prepared audio already exists with different content: {destination}")
        else:
            try:
                os.link(source_audio, destination)
            except OSError:
                shutil.copy2(source_audio, destination)

        prepared_row = dict(row)
        prepared_row["audio_path"] = destination.relative_to(ROOT).as_posix()
        prepared_row["transcript_normalised"] = normalise(prepared_row["training_text"])
        promoted.append(prepared_row)
        existing_ids.add(original_id)

    if not promoted:
        print("All approved rows have already been promoted.")
        return

    PREPARED_DIR.mkdir(parents=True, exist_ok=True)
    output_rows = existing_rows + promoted
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=PREPARED_DIR,
            prefix="manifest-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            writer.writerows(output_rows)
        os.replace(temporary_path, PREPARED_MANIFEST)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

    print(f"Promoted {len(promoted)} reviewed clips to {PREPARED_MANIFEST}")
    print("Run `python scripts/split_data.py` to rebuild the speaker-independent splits.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=500, help="number of audio clips to pseudo-label")
    parser.add_argument("--model", default="small", choices=["tiny", "base", "small", "medium", "large"],
                        help="local OpenAI Whisper model used to create review-only transcripts")
    parser.add_argument("--shuffle-buffer", type=int, default=256,
                        help="streaming shuffle buffer; larger values use more bandwidth and memory")
    parser.add_argument("--resume", action="store_true", help="continue an existing partial review manifest")
    parser.add_argument("--promote-reviewed", action="store_true",
                        help="copy only rows marked approved from the review manifest into prepared data")
    args = parser.parse_args()

    if args.promote_reviewed:
        if args.resume:
            raise SystemExit("--resume cannot be used with --promote-reviewed")
        promote_reviewed()
    else:
        fetch(args)


if __name__ == "__main__":
    main()
