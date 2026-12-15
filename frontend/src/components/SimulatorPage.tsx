import { useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ChevronDown,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import type {
  GenerateRequestPayload,
  GenerateRunResponse,
  PatternCatalogItem,
  QTCorrectionMethod,
} from "../types/ecg";
import { EcgViewer } from "./EcgViewer";
import { WaterButton } from "./ui/WaterButton";

interface SimulatorPageProps {
  patterns: PatternCatalogItem[];
  formState: GenerateRequestPayload;
  onChangeForm: (next: GenerateRequestPayload) => void;
  onSelectPatternPreset: (patternId: string) => void;
  onResetPreset: () => void;
  onGenerate: () => void;
  generating: boolean;
  generationError: string | null;
  lastRun: GenerateRunResponse | null;
  onOpenValidation: () => void;
}

export function SimulatorPage({
  patterns,
  formState,
  onChangeForm,
  onSelectPatternPreset,
  onResetPreset,
  onGenerate,
  generating,
  generationError,
  lastRun,
  onOpenValidation,
}: SimulatorPageProps) {
  const [downloadErr, setDownloadErr] = useState<string | null>(null);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const handleSubmit = (ev: FormEvent<HTMLFormElement>) => {
    ev.preventDefault();
    onGenerate();
  };

  const updateField = <K extends keyof GenerateRequestPayload>(
    key: K,
    value: GenerateRequestPayload[K],
  ) => {
    onChangeForm({ ...formState, [key]: value });
  };

  const updateAdvanced = <K extends keyof GenerateRequestPayload["advanced"]>(
    key: K,
    value: GenerateRequestPayload["advanced"][K],
  ) => {
    onChangeForm({
      ...formState,
      advanced: { ...formState.advanced, [key]: value },
    });
  };

  const summary = lastRun?.validation.summary;
  const autoStatus = lastRun?.validation.automated_numerical_status;
  const prec = summary?.precordial_r_progression;

  return (
    <div
      id="panel-simulator"
      role="tabpanel"
      aria-labelledby="nav-tab-simulator"
      className="grid grid-cols-1 gap-5 lg:grid-cols-[20.5rem_minmax(0,1fr)]"
    >
      {/* Left: Compact Scientific Parameter Control Panel */}
      <aside className="lumin-card h-fit p-4 lg:sticky lg:top-[5.1rem]">
        <div className="mb-3.5 flex items-center justify-between gap-2">
          <div>
            <h1 className="text-base font-semibold tracking-tight text-ink">
              Simulation Parameters
            </h1>
            <p className="text-xs text-muted">
              Shared 3D cardiac dipole model
            </p>
          </div>
          <span className="flex-none whitespace-nowrap rounded-full border border-hairline bg-elevated px-2.5 py-0.5 font-mono text-[11px] font-semibold text-muted">
            {formState.sampling_rate_hz} Hz
          </span>
        </div>

        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-3.5" aria-label="ECG simulation controls">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="pattern-select" className="text-xs font-semibold text-ink">
              Registered Pattern Preset
            </label>
            <select
              id="pattern-select"
              name="pattern_id"
              value={formState.pattern_id}
              onChange={(ev) => onSelectPatternPreset(ev.target.value)}
              className="lumin-input cursor-pointer"
            >
              {patterns.map((p) => (
                <option key={p.metadata.pattern_id} value={p.metadata.pattern_id}>
                  {p.metadata.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1">
              <label htmlFor="hr-input" className="text-xs font-medium text-muted">
                Heart Rate <span className="font-mono text-[10px]">(bpm)</span>
              </label>
              <input
                id="hr-input"
                name="heart_rate_bpm"
                type="number"
                step="1"
                min="35"
                max="200"
                value={formState.heart_rate_bpm}
                onChange={(ev) => updateField("heart_rate_bpm", Number(ev.target.value))}
                className="lumin-input font-mono"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="pr-input" className="text-xs font-medium text-muted">
                PR Interval <span className="font-mono text-[10px]">(ms)</span>
              </label>
              <input
                id="pr-input"
                name="pr_interval_ms"
                type="number"
                step="1"
                min="90"
                max="320"
                value={formState.pr_interval_ms}
                onChange={(ev) => updateField("pr_interval_ms", Number(ev.target.value))}
                className="lumin-input font-mono"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="qrs-input" className="text-xs font-medium text-muted">
                QRS Duration <span className="font-mono text-[10px]">(ms)</span>
              </label>
              <input
                id="qrs-input"
                name="qrs_duration_ms"
                type="number"
                step="1"
                min="60"
                max="220"
                value={formState.qrs_duration_ms}
                onChange={(ev) => updateField("qrs_duration_ms", Number(ev.target.value))}
                className="lumin-input font-mono"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="qtc-input" className="text-xs font-medium text-muted">
                QTc Target <span className="font-mono text-[10px]">(ms)</span>
              </label>
              <input
                id="qtc-input"
                name="qtc_ms"
                type="number"
                step="1"
                min="320"
                max="620"
                value={formState.qtc_ms}
                onChange={(ev) => updateField("qtc_ms", Number(ev.target.value))}
                className="lumin-input font-mono"
              />
            </div>
          </div>

          <fieldset className="flex flex-col gap-1.5 border-0 p-0">
            <legend className="mb-1 text-xs font-medium text-muted">
              QT Correction Formula
            </legend>
            <div className="grid grid-cols-2 gap-2">
              {(["bazett", "fridericia"] as QTCorrectionMethod[]).map((method) => {
                const checked = formState.qt_correction === method;
                return (
                  <label
                    key={method}
                    className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      checked
                        ? "border-[var(--lumin-lime)] bg-[var(--lumin-lime)] text-[var(--lumin-lime-ink)]"
                        : "border-hairline bg-elevated text-muted hover:text-ink"
                    }`}
                  >
                    <input
                      type="radio"
                      name="qt_correction"
                      value={method}
                      checked={checked}
                      onChange={() => updateField("qt_correction", method)}
                      className="sr-only"
                    />
                    <span className="capitalize">{method}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          <div className="flex flex-col gap-1">
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="axis-input" className="font-medium text-muted">
                Frontal Electrical Axis
              </label>
              <span className="font-mono font-semibold text-ink">
                {formState.electrical_axis_deg > 0 ? "+" : ""}
                {formState.electrical_axis_deg}°
              </span>
            </div>
            <input
              id="axis-input"
              name="electrical_axis_deg"
              type="number"
              step="5"
              min="-90"
              max="180"
              value={formState.electrical_axis_deg}
              onChange={(ev) => updateField("electrical_axis_deg", Number(ev.target.value))}
              className="lumin-input font-mono"
            />
          </div>

          <details
            open={advancedOpen}
            onToggle={(ev) => setAdvancedOpen(ev.currentTarget.open)}
            className="lumin-details rounded-xl border border-hairline bg-elevated/60"
          >
            <summary className="flex items-center justify-between gap-2 px-3 py-2.5 text-xs font-semibold text-ink">
              <span className="inline-flex items-center gap-1.5">
                <SlidersHorizontal className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                <span>Advanced Morphology</span>
              </span>
              <ChevronDown
                className={`h-3.5 w-3.5 text-muted transition-transform ${advancedOpen ? "rotate-180" : ""}`}
                aria-hidden="true"
              />
            </summary>

            <div className="grid grid-cols-2 gap-2.5 border-t border-hairline p-3">
              <div className="flex flex-col gap-1">
                <label htmlFor="adv-p-dur" className="text-[11px] text-muted">
                  P Duration (ms)
                </label>
                <input
                  id="adv-p-dur"
                  type="number"
                  step="2"
                  min="45"
                  max="140"
                  value={formState.advanced.p_duration_ms}
                  onChange={(ev) => updateAdvanced("p_duration_ms", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-p-amp" className="text-[11px] text-muted">
                  P Amp (mV)
                </label>
                <input
                  id="adv-p-amp"
                  type="number"
                  step="0.01"
                  min="0.04"
                  max="0.45"
                  value={formState.advanced.p_amplitude_mv}
                  onChange={(ev) => updateAdvanced("p_amplitude_mv", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-qrs-scale" className="text-[11px] text-muted">
                  QRS Scale
                </label>
                <input
                  id="adv-qrs-scale"
                  type="number"
                  step="0.05"
                  min="0.4"
                  max="2.0"
                  value={formState.advanced.qrs_amplitude_scale}
                  onChange={(ev) => updateAdvanced("qrs_amplitude_scale", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-t-amp" className="text-[11px] text-muted">
                  T Amp (mV)
                </label>
                <input
                  id="adv-t-amp"
                  type="number"
                  step="0.02"
                  min="0.05"
                  max="0.9"
                  value={formState.advanced.t_amplitude_mv}
                  onChange={(ev) => updateAdvanced("t_amplitude_mv", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-term-amp" className="text-[11px] text-muted">
                  Basal Vec (mV)
                </label>
                <input
                  id="adv-term-amp"
                  type="number"
                  step="0.02"
                  min="0"
                  max="1.2"
                  value={formState.advanced.terminal_vector_amplitude_mv}
                  onChange={(ev) =>
                    updateAdvanced("terminal_vector_amplitude_mv", Number(ev.target.value))
                  }
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-term-ang" className="text-[11px] text-muted">
                  Basal Axis (°)
                </label>
                <input
                  id="adv-term-ang"
                  type="number"
                  step="2"
                  min="-180"
                  max="180"
                  value={formState.advanced.terminal_vector_angle_deg}
                  onChange={(ev) =>
                    updateAdvanced("terminal_vector_angle_deg", Number(ev.target.value))
                  }
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-st-mv" className="text-[11px] text-muted">
                  ST Shift (mV)
                </label>
                <input
                  id="adv-st-mv"
                  type="number"
                  step="0.01"
                  min="-0.4"
                  max="0.4"
                  value={formState.advanced.st_displacement_mv}
                  onChange={(ev) => updateAdvanced("st_displacement_mv", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="adv-seed" className="text-[11px] text-muted">
                  Seed
                </label>
                <input
                  id="adv-seed"
                  type="number"
                  step="1"
                  min="0"
                  value={formState.seed}
                  onChange={(ev) => updateField("seed", Number(ev.target.value))}
                  className="lumin-input !min-h-[2rem] !py-1 font-mono text-xs"
                />
              </div>

              <div className="col-span-2 flex items-center justify-between pt-1">
                <label htmlFor="adv-var-toggle" className="flex items-center gap-2 text-xs text-ink">
                  <input
                    id="adv-var-toggle"
                    type="checkbox"
                    checked={formState.advanced.variability_enabled}
                    onChange={(ev) => updateAdvanced("variability_enabled", ev.target.checked)}
                    className="h-4 w-4 rounded"
                  />
                  <span>Seeded RR / respiration variability</span>
                </label>
              </div>
            </div>
          </details>

          <div className="flex items-center gap-2 pt-1">
            <WaterButton
              id="generate-ecg-btn"
              type="submit"
              tone="lime"
              disabled={generating}
              className="flex-1"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{generating ? "Synthesizing..." : "Generate ECG"}</span>
            </WaterButton>

            <WaterButton
              id="reset-preset-btn"
              type="button"
              tone="ghost"
              disabled={generating}
              onClick={onResetPreset}
              title="Reset parameters to Normal Sinus defaults"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset</span>
            </WaterButton>
          </div>

          <div role="status" aria-live="polite" className="text-xs">
            {generationError ? (
              <div
                data-testid="generation-error"
                className="flex items-start gap-2 rounded-xl border border-fail/40 bg-fail/10 p-3 text-fail"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 flex-none" aria-hidden="true" />
                <div>
                  <div className="font-semibold">Parameter validation rejected</div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-ink/90">
                    {generationError}
                  </p>
                  {lastRun ? (
                    <p className="mt-1 text-[11px] text-muted">
                      Last valid ECG (run <span className="font-mono">{lastRun.run_id}</span>) preserved.
                    </p>
                  ) : null}
                </div>
              </div>
            ) : downloadErr ? (
              <div className="rounded-xl border border-fail/40 bg-fail/10 p-2.5 text-fail">
                {downloadErr}
              </div>
            ) : (
              <div className="flex items-center justify-between rounded-xl border border-hairline bg-elevated/70 px-3 py-2 text-[11px] text-muted">
                <span>Status</span>
                <span data-testid="generation-status" className="font-mono font-semibold text-ink">
                  {generating
                    ? "Running synthesis & audit..."
                    : lastRun
                      ? `Ready · Run ${lastRun.run_id}`
                      : "Initializing"}
                </span>
              </div>
            )}
          </div>
        </form>
      </aside>

      {/* Right: Independent Measured Metrics Strip + Calibrated ECG Workspace */}
      <section className="flex min-w-0 flex-col gap-4">
        {lastRun && summary ? (
          <div className="lumin-card p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-ink">
                  Independent Signal-Derived Measurements
                </h2>
                <span className="status-pill" data-status={autoStatus}>
                  {autoStatus === "PASS" ? (
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  <span>Automated: {autoStatus}</span>
                </span>
                <span className="status-pill" data-status="HUMAN REVIEW REQUIRED">
                  <span>Morphology: HUMAN REVIEW REQUIRED</span>
                </span>
              </div>
              <button
                type="button"
                onClick={onOpenValidation}
                className="text-xs font-medium text-muted underline underline-offset-4 hover:text-ink"
              >
                Inspect full audit →
              </button>
            </div>

            <div
              data-testid="measured-summary-grid"
              className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-6"
            >
              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">Measured HR</div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-hr">
                  {summary.heart_rate_bpm.toFixed(1)} <span className="text-xs font-normal text-muted">bpm</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  RR {summary.rr_interval_ms.toFixed(0)} ms
                </div>
              </div>

              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">PR Interval</div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-pr">
                  {summary.pr_interval_ms !== null ? summary.pr_interval_ms.toFixed(1) : "—"} <span className="text-xs font-normal text-muted">ms</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  II P: {summary.p_polarity_lead_ii}
                </div>
              </div>

              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">QRS Duration</div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-qrs">
                  {summary.qrs_duration_ms.toFixed(1)} <span className="text-xs font-normal text-muted">ms</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  Axis {summary.frontal_qrs_axis_deg >= 0 ? "+" : ""}
                  {summary.frontal_qrs_axis_deg.toFixed(0)}°
                </div>
              </div>

              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">Physical QT</div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-qt">
                  {summary.qt_interval_ms.toFixed(1)} <span className="text-xs font-normal text-muted">ms</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  Tangent {summary.qt_tangent_reference_ms.toFixed(0)} ms
                </div>
              </div>

              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">
                  QTc ({lastRun.configuration.qt_correction === "bazett" ? "Bazett" : "Fridericia"})
                </div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-qtc">
                  {(lastRun.configuration.qt_correction === "bazett"
                    ? summary.qtc_bazett_ms
                    : summary.qtc_fridericia_ms
                  ).toFixed(1)}{" "}
                  <span className="text-xs font-normal text-muted">ms</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  {lastRun.configuration.qt_correction === "bazett"
                    ? `QTcF ${summary.qtc_fridericia_ms.toFixed(1)} ms`
                    : `QTcB ${summary.qtc_bazett_ms.toFixed(1)} ms`}
                </div>
              </div>

              <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2.5">
                <div className="text-[11px] text-muted">Precordial R</div>
                <div className="mt-0.5 font-mono text-base font-semibold text-ink" data-testid="metric-precordial">
                  {prec?.V1?.r_mv.toFixed(2)}→{prec?.V6?.r_mv.toFixed(2)} <span className="text-xs font-normal text-muted">mV</span>
                </div>
                <div className="font-mono text-[10px] text-subtle">
                  V1→V6 · V3 R/S {prec?.V3?.r_to_s.toFixed(2)}
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {lastRun ? (
          <EcgViewer run={lastRun} onDownloadError={setDownloadErr} />
        ) : (
          <div className="lumin-card flex min-h-[420px] items-center justify-center p-8 text-sm text-muted">
            Synthesizing calibrated 12-lead ECG...
          </div>
        )}
      </section>
    </div>
  );
}
