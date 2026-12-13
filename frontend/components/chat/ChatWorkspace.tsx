"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import TranscriptionResult, { type TranscriptionItem } from "@/components/chat/TranscriptionResult";
import { getApiErrorMessage } from "@/lib/api/client";
import { analyseRecording, saveSpeech, uploadAudio } from "@/lib/api/endpoints";
import { useSettings } from "@/lib/api/SettingsProvider";
import type { RecordingSettings } from "@/lib/api/types";
import { useOptions, type AppOptions } from "@/lib/api/useOptions";
import { useRecorder } from "@/lib/audio/useRecorder";
import { env } from "@/lib/env";
import { formatDuration, labelFor } from "@/lib/format";
import { routes } from "@/lib/routes";

const settingsSchema = z.object({
  language: z.string().min(1, "Choose a language."),
  recognition_model: z.string().min(1, "Choose a dialect recognition model."),
  translation_model: z.string().min(1, "Choose a translation model."),
});

// The audio file and settings are kept so a failed save or transcription can be retried.
type ResultEntry = TranscriptionItem & { file: File; settings: RecordingSettings };

const fields: { name: keyof RecordingSettings; label: string; pick: (options: AppOptions) => { id: string; label: string }[] }[] = [
  { name: "language", label: "Language", pick: (options) => options.languages },
  { name: "recognition_model", label: "Dialect recognition model", pick: (options) => options.models.recognition },
  { name: "translation_model", label: "Translation model", pick: (options) => options.models.translation },
];

export default function ChatWorkspace({ compact = false }: { compact?: boolean }) {
  const { options, error: optionsError, retry: retryOptions } = useOptions();
  const { settings } = useSettings();
  const recorder = useRecorder();
  const [items, setItems] = useState<ResultEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  // Settings are captured when recording starts; the dropdowns are locked while recording.
  const recordingSettingsRef = useRef<RecordingSettings | null>(null);
  const form = useForm<RecordingSettings>({
    resolver: zodResolver(settingsSchema),
    defaultValues: { language: "", recognition_model: "", translation_model: "" },
  });
  const { errors } = form.formState;

  // Pre-select the user's saved defaults, falling back to the first option of each dropdown.
  useEffect(() => {
    if (!options) return;
    const defaults = settings?.defaults;
    form.reset(
      Object.fromEntries(
        fields.map((field) => {
          const items = field.pick(options);
          const saved = defaults?.[field.name];
          return [field.name, items.some((item) => item.id === saved) ? saved : (items[0]?.id ?? "")];
        }),
      ) as RecordingSettings,
    );
  }, [options, settings, form]);

  async function validSettings() {
    if (await form.trigger()) return form.getValues();
    setError("Choose every option under Recording settings first.");
    return null;
  }

  function update(key: string, changes: Partial<ResultEntry>) {
    setItems((current) => current.map((item) => (item.key === key ? { ...item, ...changes } : item)));
  }

  /** Saves the audio (unless already saved), then transcribes it and shows the result below. */
  async function process(entry: ResultEntry) {
    let recording = entry.recording;
    if (!recording) {
      update(entry.key, { stage: "saving", error: undefined });
      try {
        recording = await (entry.source === "speak" ? saveSpeech : uploadAudio)(entry.file, entry.settings);
      } catch (caught) {
        update(entry.key, { stage: "error", error: getApiErrorMessage(caught, "The recording could not be saved.") });
        return;
      }
    }
    update(entry.key, { stage: "transcribing", recording, error: undefined });
    try {
      const analysed = await analyseRecording(recording.id, {
        recognition_model: entry.settings.recognition_model,
        translation_model: entry.settings.translation_model,
      });
      update(entry.key, { stage: "done", recording: analysed });
    } catch (caught) {
      update(entry.key, {
        stage: "error",
        error: `${getApiErrorMessage(caught, "Transcription failed.")} Your audio is saved, so you can try again.`,
      });
    }
  }

  async function save(file: File, source: "speak" | "upload", settings: RecordingSettings) {
    const entry: ResultEntry = { key: crypto.randomUUID(), name: file.name, source, language: settings.language, stage: "saving", file, settings };
    setItems((current) => [entry, ...current]);
    await process(entry);
  }

  async function toggleSpeak() {
    setError(null);
    if (recorder.isRecording) {
      const file = await recorder.stop();
      const settings = recordingSettingsRef.current;
      recordingSettingsRef.current = null;
      if (settings) await save(file, "speak", settings);
      return;
    }
    const settings = await validSettings();
    if (!settings) return;
    try {
      recordingSettingsRef.current = settings;
      await recorder.start();
    } catch (caught) {
      recordingSettingsRef.current = null;
      setError(caught instanceof Error ? caught.message : "Recording could not start.");
    }
  }

  async function handleUpload(file: File | undefined) {
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (!file) return;
    setError(null);
    if (!file.type.startsWith("audio/")) return setError("Choose an audio file.");
    if (file.size > env.maxAudioUploadBytes) return setError(`Choose a file smaller than ${env.maxAudioUploadMb} MB.`);
    const settings = await validSettings();
    if (settings) await save(file, "upload", settings);
  }

  const ringScale = 1 + recorder.level * 0.6;

  return (
    <div className={`mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[19rem_minmax(0,1fr)] lg:px-10 xl:grid-cols-[21rem_minmax(0,1fr)] ${compact ? "lg:min-h-0 lg:flex-1 lg:grid-rows-[minmax(0,1fr)] lg:gap-3 lg:overflow-hidden lg:py-3" : ""}`}>
      <section className={`card h-fit p-6 lg:sticky lg:top-24 ${compact ? "lg:top-3 lg:max-h-full lg:overflow-y-auto lg:p-4" : ""}`} aria-labelledby="settings-heading">
        <div className={`mb-5 h-1.5 w-16 rounded-full bg-gradient-to-r from-brand via-warm to-accent ${compact ? "lg:mb-3" : ""}`} aria-hidden="true" />
        <h2 id="settings-heading" className="text-lg font-semibold text-heading">Recording settings</h2>
        <p className={`mt-1 text-sm leading-6 text-muted ${compact ? "lg:text-xs lg:leading-4" : ""}`}>Saved with every recording and used when you analyse it.</p>
        {optionsError && (
          <div className="mt-4 flex items-start justify-between gap-2 rounded-xl bg-danger-soft p-3 text-sm text-danger" role="alert">
            <span>{optionsError}</span>
            <button type="button" className="shrink-0 font-semibold underline" onClick={retryOptions}>Retry</button>
          </div>
        )}
        <form className={`mt-5 grid gap-5 ${compact ? "lg:mt-3 lg:gap-3" : ""}`} onSubmit={(event) => event.preventDefault()}>
          {fields.map((field) => (
            <label key={field.name} className="field-label">
              {field.label}
              <select
                className="input"
                disabled={!options || recorder.isRecording}
                aria-invalid={Boolean(errors[field.name])}
                {...form.register(field.name)}
              >
                {!options && <option value="">Loading…</option>}
                {options && field.pick(options).map((option) => (
                  <option key={option.id} value={option.id}>{option.label}</option>
                ))}
              </select>
              {errors[field.name] && <span className="field-error">{errors[field.name]?.message}</span>}
            </label>
          ))}
        </form>
      </section>

      <div className={`grid min-w-0 content-start gap-6 ${compact ? "lg:min-h-0 lg:grid-rows-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:gap-3 lg:overflow-hidden" : ""}`}>
        <section className={`card relative flex flex-col items-center overflow-hidden px-6 py-10 text-center sm:py-12 ${compact ? "lg:min-h-0 lg:justify-center lg:px-5 lg:py-2" : ""}`} aria-labelledby="speak-heading">
          <span className="absolute -left-16 -top-20 h-44 w-44 rounded-full bg-brand-soft/70 blur-2xl" aria-hidden="true" />
          <span className="absolute -bottom-20 -right-16 h-44 w-44 rounded-full bg-accent-soft/70 blur-2xl" aria-hidden="true" />
          <h2 id="speak-heading" className={`text-xl font-semibold tracking-tight text-heading sm:text-2xl ${compact ? "lg:text-base" : ""}`}>
            {recorder.isRecording ? "Listening…" : "Speak in Malay + English or Tamil + English"}
          </h2>
          <p className={`mt-2 text-[15px] text-muted ${compact ? "lg:mt-0 lg:text-xs lg:leading-4" : ""}`}>
            {recorder.isRecording ? "Tap again to stop. The transcription appears below." : "Tap the microphone to start recording."}
          </p>

          <div className={`relative mt-8 flex h-32 w-32 items-center justify-center ${compact ? "lg:mt-1 lg:h-16 lg:w-16" : ""}`}>
            {recorder.isRecording && (
              <span
                className="absolute inset-0 rounded-full bg-brand/20 transition-transform duration-75"
                style={{ transform: `scale(${ringScale})` }}
                aria-hidden="true"
              />
            )}
            <button
              type="button"
              onClick={() => void toggleSpeak()}
              disabled={!options}
              aria-pressed={recorder.isRecording}
              aria-label={recorder.isRecording ? "Stop and save recording" : "Start speaking"}
              className={`relative flex h-24 w-24 items-center justify-center rounded-full text-white shadow-xl shadow-brand/30 transition-all duration-200 hover:scale-105 active:scale-95 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand disabled:opacity-50 ${
                recorder.isRecording ? "bg-danger" : "bg-brand hover:bg-brand-hover"
              } ${compact ? "lg:h-14 lg:w-14" : ""}`}
            >
              {recorder.isRecording ? (
                <span className="h-8 w-8 rounded-md bg-white" aria-hidden="true" />
              ) : (
                <svg className={`h-10 w-10 ${compact ? "lg:h-7 lg:w-7" : ""}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm6-3a6 6 0 0 1-12 0m6 6v3" />
                </svg>
              )}
            </button>
          </div>
          <p className={`mt-4 font-mono text-base text-muted ${compact ? "lg:mt-0 lg:text-sm" : ""}`} aria-live="polite">
            {recorder.isRecording ? formatDuration(recorder.elapsed) : "0:00"}
          </p>

          <div className={`mt-8 flex w-full max-w-sm items-center gap-4 text-sm text-muted ${compact ? "lg:mt-1 lg:gap-2 lg:text-xs" : ""}`}>
            <span className="h-px flex-1 bg-line" />or<span className="h-px flex-1 bg-line" />
          </div>
          <button
            type="button"
            className={`btn-secondary mt-6 min-h-12 px-7 ${compact ? "lg:mt-1 lg:min-h-9 lg:px-4" : ""}`}
            disabled={!options || recorder.isRecording}
            onClick={() => fileInputRef.current?.click()}
          >
            Upload audio file
          </button>
          <input ref={fileInputRef} type="file" accept="audio/*" className="hidden" onChange={(event) => void handleUpload(event.target.files?.[0])} />
          <p className={`mt-2 text-sm text-muted ${compact ? "lg:mt-0 lg:text-[11px] lg:leading-4" : ""}`}>Up to {env.maxAudioUploadMb} MB</p>
          {error && <p className="mt-5 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger" role="alert">{error}</p>}
        </section>

        <section className={`card p-6 ${compact ? "lg:flex lg:min-h-0 lg:flex-col lg:overflow-hidden lg:p-3" : ""}`} aria-labelledby="results-heading">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="results-heading" className="text-xl font-semibold tracking-tight text-heading">Transcription Results</h2>
            <Link href={routes.insights} className="rounded-lg px-2 py-1 text-sm font-semibold text-brand transition-colors hover:bg-brand-soft">All recordings →</Link>
          </div>
          {items.length === 0 ? (
            <p className={`mt-4 rounded-xl border border-dashed border-line bg-subtle/50 px-4 py-8 text-center text-[15px] text-muted ${compact ? "lg:mt-2 lg:px-3 lg:py-3 lg:text-sm" : ""}`}>Record or upload audio above. Its transcription appears here as soon as it is ready.</p>
          ) : (
            <ul className={`mt-5 divide-y divide-line ${compact ? "lg:mt-2 lg:min-h-0" : ""}`} aria-live="polite">
              {(compact ? items.slice(0, 1) : items).map((item) => (
                <TranscriptionResult
                  key={item.key}
                  item={item}
                  compact={compact}
                  languageLabel={labelFor(options?.languages ?? [], item.language)}
                  onRetry={() => void process(item)}
                  onClear={() => setItems((current) => current.filter((entry) => entry.key !== item.key))}
                  onRecordingChange={(recording) => update(item.key, { recording })}
                />
              ))}
              {compact && items.length > 1 && (
                <li className="pt-2 text-xs text-muted">
                  Showing the latest recording. <Link href={routes.insights} className="font-semibold text-brand hover:underline">View all {items.length} in Insights</Link>
                </li>
              )}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
