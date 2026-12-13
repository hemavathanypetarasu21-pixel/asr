"""Speech dataset clips: imported corpora (read-only in the app) plus users' own recordings added from the app."""

import re
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from gridfs.errors import NoFile

from src.db import get_audio_bucket, get_dataset_audio_bucket, get_dataset_clips, get_recordings

# Source id for clips added from users' own recordings (imported corpora use their dataset id).
OWN_RECORDINGS_SOURCE = "lingosync_recordings"
OWN_RECORDINGS_LICENCE = "Own recording, added with the speaker's consent"
LANGUAGE_PAIRS = {"manglish": "malay_english", "tanglish": "tamil_english"}


class DatasetClipNotFoundError(Exception):
    pass


class TranscriptNotSavedError(Exception):
    pass


def _normalise(text: str) -> str:
    """Same normalisation as training/scripts/prepare_data.py (Tamil marks kept)."""
    text = re.sub(r"[^\w\s'஀-௿]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _transcript_fields(transcript: str) -> dict:
    return {"transcript": transcript, "training_text": transcript, "transcript_normalised": _normalise(transcript)}


async def add_recording(recording: dict) -> str:
    """Copies a recording and its saved (human-checked) transcript into the dataset as a test clip.

    Returns the dataset clip id. A recording already in the dataset just gets its transcript refreshed.
    """
    transcript = recording.get("corrected_transcript")
    if not transcript:
        raise TranscriptNotSavedError
    clips = get_dataset_clips()
    existing = await clips.find_one({"source": OWN_RECORDINGS_SOURCE, "original_id": str(recording["_id"])}, {"_id": 1})
    if existing:
        await clips.update_one({"_id": existing["_id"]}, {"$set": _transcript_fields(transcript)})
        clip_id = existing["_id"]
    else:
        stream = await get_audio_bucket().open_download_stream(recording["audio_file_id"])
        audio = await stream.read()
        audio_file_id = await get_dataset_audio_bucket().upload_from_stream(
            recording["file_name"], audio,
            metadata={"content_type": recording.get("content_type"), "source": OWN_RECORDINGS_SOURCE},
        )
        result = await clips.insert_one({
            "file_name": recording["file_name"],
            "audio_file_id": audio_file_id,
            "content_type": recording.get("content_type", "application/octet-stream"),
            "duration": recording.get("duration") or 0.0,
            "language": recording["language"],
            "language_pair": LANGUAGE_PAIRS[recording["language"]],
            **_transcript_fields(transcript),
            # The model's output at the time, so accuracy on own recordings can be measured.
            "model_transcript": (recording.get("analysis") or {}).get("transcript"),
            "model": (recording.get("analysis") or {}).get("recognition_model"),
            "is_code_mixed": None,
            "speaker_id": f"user:{recording['user_id']}",
            "split": "test",
            "source": OWN_RECORDINGS_SOURCE,
            "source_url": None,
            "licence": OWN_RECORDINGS_LICENCE,
            "original_id": str(recording["_id"]),
            "imported_at": datetime.now(timezone.utc),
        })
        clip_id = result.inserted_id
    await get_recordings().update_one({"_id": recording["_id"]}, {"$set": {"dataset_clip_id": str(clip_id)}})
    return str(clip_id)


async def sync_transcript(recording: dict) -> None:
    """Keeps the dataset copy's transcript in step after the user corrects it again."""
    if recording.get("dataset_clip_id") and recording.get("corrected_transcript"):
        await get_dataset_clips().update_one(
            {"_id": ObjectId(recording["dataset_clip_id"])}, {"$set": _transcript_fields(recording["corrected_transcript"])}
        )


async def remove_recording(recording: dict) -> None:
    """Removes a recording's dataset copy (clip + audio), if it has one."""
    clip = await get_dataset_clips().find_one({"source": OWN_RECORDINGS_SOURCE, "original_id": str(recording["_id"])})
    if clip:
        try:
            await get_dataset_audio_bucket().delete(clip["audio_file_id"])
        except NoFile:
            pass
        await get_dataset_clips().delete_one({"_id": clip["_id"]})
    await get_recordings().update_one({"_id": recording["_id"]}, {"$unset": {"dataset_clip_id": ""}})


async def list_clips(filters: dict, skip: int, limit: int) -> tuple[list[dict], int]:
    collection = get_dataset_clips()
    items = await collection.find(filters).sort("_id", 1).skip(skip).limit(limit).to_list(length=limit)
    return items, await collection.count_documents(filters)


async def summary() -> list[dict]:
    """Clip count and hours per language and split, over the whole dataset."""
    pipeline = [
        {"$group": {"_id": {"language": "$language", "split": "$split"}, "clips": {"$sum": 1}, "seconds": {"$sum": "$duration"}}},
        {"$sort": {"_id.language": 1, "_id.split": 1}},
    ]
    rows = await (await get_dataset_clips().aggregate(pipeline)).to_list(length=None)
    return [{**row["_id"], "clips": row["clips"], "hours": row["seconds"] / 3600} for row in rows]


async def stream_audio(clip_id: str) -> tuple[AsyncIterator[bytes], str]:
    try:
        document = await get_dataset_clips().find_one({"_id": ObjectId(clip_id)})
    except InvalidId as error:
        raise DatasetClipNotFoundError from error
    if document is None:
        raise DatasetClipNotFoundError
    try:
        stream = await get_dataset_audio_bucket().open_download_stream(document["audio_file_id"])
    except NoFile as error:
        raise DatasetClipNotFoundError from error

    async def chunks() -> AsyncIterator[bytes]:
        try:
            while chunk := await stream.readchunk():
                yield chunk
        finally:
            await stream.close()

    return chunks(), document.get("content_type", "audio/wav")
