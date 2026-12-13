"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import RecordingItem from "@/components/insights/RecordingItem";
import { getApiErrorMessage } from "@/lib/api/client";
import { getRecordings } from "@/lib/api/endpoints";
import type { Recording } from "@/lib/api/types";
import { useOptions } from "@/lib/api/useOptions";
import { routes } from "@/lib/routes";

const PAGE_SIZE = 20;

export default function InsightsWorkspace() {
  const { options } = useOptions();
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [total, setTotal] = useState(0);
  const [analysed, setAnalysed] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (skip: number) => {
    setIsLoading(true);
    setError(null);
    try {
      const page = await getRecordings({ skip, limit: PAGE_SIZE });
      setRecordings((current) => (skip === 0 ? page.items : [...current, ...page.items]));
      setTotal(page.total);
      setAnalysed(page.analysed);
    } catch (caught) {
      setError(getApiErrorMessage(caught, "Recordings could not be loaded."));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    // Initial fetch on mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load(0);
  }, [load]);

  return (
    <div className="mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:px-10">
      <section className="grid gap-4 sm:grid-cols-3" aria-label="Summary">
        {[
          { label: "Recordings", value: total },
          { label: "Analysed", value: analysed },
          { label: "Waiting for analysis", value: total - analysed },
        ].map((stat) => (
          <div key={stat.label} className="card px-6 py-5 transition-shadow duration-200 hover:shadow-md">
            <p className="text-sm font-medium text-muted">{stat.label}</p>
            <p className="mt-1 text-3xl font-bold tracking-tight text-heading">{stat.value}</p>
          </div>
        ))}
      </section>

      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold tracking-tight text-heading">Recordings</h2>
        <button type="button" className="btn-secondary" onClick={() => void load(0)} disabled={isLoading}>Refresh</button>
      </div>

      {error && <p className="rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger" role="alert">{error}</p>}

      {isLoading && recordings.length === 0 ? (
        <p className="card py-12 text-center text-[15px] text-muted" role="status">Loading recordings…</p>
      ) : recordings.length === 0 && !error ? (
        <div className="card px-6 py-12 text-center">
          <p className="text-lg font-semibold text-heading">No recordings yet</p>
          <p className="mt-1 text-[15px] text-muted">Speak or upload audio in Chat, then analyse it here.</p>
          <Link href={routes.chat} className="btn-primary mt-5">Go to chat</Link>
        </div>
      ) : (
        <ul className="grid gap-3">
          {recordings.map((recording) => (
            <RecordingItem
              key={recording.id}
              recording={recording}
              options={options}
              onChange={(updated) => {
                if (!recording.analysis) setAnalysed((current) => current + 1);
                setRecordings((current) => current.map((item) => (item.id === updated.id ? updated : item)));
              }}
              onDelete={(id) => {
                if (recording.analysis) setAnalysed((current) => current - 1);
                setRecordings((current) => current.filter((item) => item.id !== id));
                setTotal((current) => current - 1);
              }}
            />
          ))}
        </ul>
      )}

      {recordings.length < total && (
        <button type="button" className="btn-secondary justify-self-center" onClick={() => void load(recordings.length)} disabled={isLoading}>
          {isLoading ? "Loading…" : "Load more"}
        </button>
      )}
    </div>
  );
}
