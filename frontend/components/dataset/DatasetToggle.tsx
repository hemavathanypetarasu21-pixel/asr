"use client";

import Link from "next/link";
import { useState } from "react";
import { getApiErrorMessage } from "@/lib/api/client";
import { addRecordingToDataset, removeRecordingFromDataset } from "@/lib/api/endpoints";
import type { Recording } from "@/lib/api/types";
import { routes } from "@/lib/routes";

/**
 * Adds a recording with its saved (human-checked) transcript to the speech dataset as a test clip,
 * or removes it again. `hasUnsavedEdits` blocks adding text that has not been saved yet.
 */
export default function DatasetToggle({
  recording,
  hasUnsavedEdits = false,
  onChange,
}: {
  recording: Recording;
  hasUnsavedEdits?: boolean;
  onChange: (recording: Recording) => void;
}) {
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inDataset = Boolean(recording.dataset_clip_id);
  const canAdd = Boolean(recording.corrected_transcript) && !hasUnsavedEdits;

  async function toggle() {
    setError(null);
    setIsBusy(true);
    try {
      onChange(await (inDataset ? removeRecordingFromDataset : addRecordingToDataset)(recording.id));
    } catch (caught) {
      setError(getApiErrorMessage(caught, inDataset ? "It could not be removed from the dataset." : "It could not be added to the dataset."));
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div className="grid gap-1">
      <div className="flex flex-wrap items-center gap-2">
        {inDataset && (
          <Link href={routes.dataset} className="rounded-full bg-accent-soft px-2 py-0.5 text-xs font-semibold text-accent hover:underline">
            In dataset ✓
          </Link>
        )}
        <button
          type="button"
          className="btn-secondary"
          onClick={() => void toggle()}
          disabled={isBusy || (!inDataset && !canAdd)}
          title={inDataset ? "Remove this recording's copy from the dataset" : "Add this recording and its saved transcript to the dataset as a test clip"}
        >
          {isBusy ? "Working…" : inDataset ? "Remove from dataset" : "Add to dataset"}
        </button>
      </div>
      <p className="text-xs leading-5 text-muted">
        {inDataset
          ? "Saved corrections update the dataset copy automatically."
          : canAdd
            ? "Only add recordings where the speaker agreed to their voice being used."
            : "Save the corrected transcript first, then add it to the dataset."}
      </p>
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}
