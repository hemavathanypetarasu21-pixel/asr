import csv
from argparse import Namespace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import whisper
from scripts import fetch_zhagaram_tanglish as importer
from scripts.package_for_colab import assert_exportable
from scripts.split_data import approved_rows


def test_approved_rows_excludes_pending_and_unknown_statuses() -> None:
    manifest = pd.DataFrame(
        {
            "original_id": ["pending", "approved", "unknown"],
            "review_status": ["pending", "approved", ""],
        }
    )

    result = approved_rows(manifest)

    assert result.original_id.tolist() == ["approved"]


def test_approved_rows_preserves_legacy_manifests() -> None:
    manifest = pd.DataFrame({"original_id": ["existing"]})

    assert approved_rows(manifest).equals(manifest)


def test_package_rejects_gated_audio() -> None:
    manifest = pd.DataFrame({"source": ["zhagaramlabs_tamil_tanglish"]})

    with pytest.raises(SystemExit, match="prohibit re-hosting raw audio"):
        assert_exportable(manifest, "train")


def test_package_allows_unrestricted_audio() -> None:
    manifest = pd.DataFrame({"source": ["emilia_malaysian_podcast"]})

    assert_exportable(manifest, "train")


def test_promotion_copies_only_approved_reviewed_rows(tmp_path, monkeypatch) -> None:
    root = tmp_path
    review_dir = root / "data" / "review" / importer.SOURCE
    review_audio = review_dir / "audio" / "clip.wav"
    review_audio.parent.mkdir(parents=True)
    review_audio.write_bytes(b"test audio")
    review_manifest = review_dir / "manifest.csv"
    rows = [
        {
            "audio_path": review_audio.relative_to(root).as_posix(),
            "transcript": "naan varen",
            "training_text": "naan varen",
            "transcript_normalised": "naan varen",
            "language_pair": "tamil_english",
            "source": importer.SOURCE,
            "speaker_id": "conversation-1",
            "duration": "4.0",
            "licence": importer.LICENCE,
            "is_code_mixed": "True",
            "original_id": "segment-1",
            "review_status": "approved",
            "label_method": "whisper_pseudo",
            "label_model": "small",
            "tanglish_score": "0.8",
            "acoustic_ta_prob": "0.7",
            "acoustic_en_prob": "0.3",
        },
        {
            "audio_path": review_audio.relative_to(root).as_posix(),
            "transcript": "pending",
            "training_text": "pending",
            "transcript_normalised": "pending",
            "language_pair": "tamil_english",
            "source": importer.SOURCE,
            "speaker_id": "conversation-1",
            "duration": "4.0",
            "licence": importer.LICENCE,
            "is_code_mixed": "True",
            "original_id": "segment-2",
            "review_status": "pending",
            "label_method": "whisper_pseudo",
            "label_model": "small",
            "tanglish_score": "0.8",
            "acoustic_ta_prob": "0.7",
            "acoustic_en_prob": "0.3",
        },
    ]
    with review_manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=importer.MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    prepared_dir = root / "data" / "prepared" / importer.SOURCE
    monkeypatch.setattr(importer, "ROOT", root)
    monkeypatch.setattr(importer, "REVIEW_DIR", review_dir)
    monkeypatch.setattr(importer, "REVIEW_MANIFEST", review_manifest)
    monkeypatch.setattr(importer, "PREPARED_DIR", prepared_dir)
    monkeypatch.setattr(importer, "PREPARED_MANIFEST", prepared_dir / "manifest.csv")

    importer.promote_reviewed()

    promoted, fields = importer.read_manifest(prepared_dir / "manifest.csv")
    assert fields == importer.MANIFEST_FIELDS
    assert [row["original_id"] for row in promoted] == ["segment-1"]
    assert (root / promoted[0]["audio_path"]).read_bytes() == b"test audio"


def test_fetch_writes_pseudo_labels_to_review_only(tmp_path, monkeypatch) -> None:
    root = tmp_path
    review_dir = root / "data" / "review" / importer.SOURCE
    monkeypatch.setattr(importer, "ROOT", root)
    monkeypatch.setattr(importer, "REVIEW_DIR", review_dir)
    monkeypatch.setattr(importer, "REVIEW_MANIFEST", review_dir / "manifest.csv")
    monkeypatch.setattr(
        importer,
        "load_stream",
        lambda _shuffle_buffer: iter(
            [
                {
                    "segment_id": "segment-1",
                    "conversation_id": "conversation-1",
                    "language_style": "tanglish",
                    "audio": {
                        "array": np.full(64_000, 0.1, dtype=np.float32),
                        "sampling_rate": importer.SAMPLE_RATE,
                    },
                    "tanglish_score": 0.8,
                    "acoustic_ta_prob": 0.7,
                    "acoustic_en_prob": 0.3,
                }
            ]
        ),
    )

    class FakeWhisper:
        device = SimpleNamespace(type="cpu")

        def transcribe(self, *_args, **_kwargs):
            return {"text": "நான் office போறேன்"}

    monkeypatch.setattr(whisper, "load_model", lambda _model: FakeWhisper())

    importer.fetch(Namespace(limit=1, shuffle_buffer=1, resume=False, model="tiny"))

    rows, _ = importer.read_manifest(review_dir / "manifest.csv")
    assert len(rows) == 1
    assert rows[0]["review_status"] == "pending"
    assert rows[0]["label_method"] == "whisper_pseudo"
    assert (root / rows[0]["audio_path"]).is_file()
