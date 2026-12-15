import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ClipboardList,
  Download,
  Info,
  ShieldCheck,
} from "lucide-react";
import { triggerFileDownload } from "../services/api";
import type { GenerateRunResponse } from "../types/ecg";
import { WaterButton } from "./ui/WaterButton";

interface ValidationPageProps {
  run: GenerateRunResponse | null;
}

function formatCellValue(val: unknown): string {
  if (val === null || val === undefined) return "—";
  if (typeof val === "number") {
    if (Math.abs(val) > 0 && Math.abs(val) < 1e-4) return val.toExponential(2);
    return Number.isInteger(val) ? String(val) : val.toFixed(3);
  }
  if (typeof val === "object") {
    return Object.entries(val as Record<string, unknown>)
      .map(([k, v]) => `${k}: ${formatCellValue(v)}`)
      .join(", ");
  }
  return String(val);
}

export function ValidationPage({ run }: ValidationPageProps) {
  const [expandedMetric, setExpandedMetric] = useState<string | null>(null);

  if (!run) {
    return (
      <div className="lumin-card p-8 text-center text-sm text-muted">
        Generate an ECG in the Simulator to inspect independent validation results.
      </div>
    );
  }

  const v = run.validation;
  const metricEntries = Object.entries(v.metrics);
  const imageChecks = v.image_audit ? Object.entries(v.image_audit.checks) : [];
  const identities = v.lead_identities ?? {};

  return (
    <section
      id="panel-validation"
      role="tabpanel"
      aria-labelledby="nav-tab-validation"
      className="flex flex-col gap-5"
    >
      <div className="lumin-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-wider text-muted">
              Independent Signal &amp; Export Calibration Audit · Pattern `{v.pattern_id}`
            </span>
            <h1 className="mt-1 text-xl font-semibold tracking-tight text-ink">
              Validation &amp; Evidence Dashboard
            </h1>
            <p className="mt-1 max-w-3xl text-xs leading-relaxed text-muted">
              All values below are measured independently from raw sampled voltages and rendered
              300 DPI PNG pixels — never copied from generator target inputs.{" "}
              {v.engineering_tolerances_note}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <WaterButton
              tone="black"
              onClick={() =>
                void triggerFileDownload(
                  run.urls.report_md,
                  `cardiotrace_${v.pattern_id}_${run.run_id}_validation_report.md`,
                )
              }
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Download Report (.md)</span>
            </WaterButton>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="flex items-start justify-between gap-3 rounded-xl border border-hairline bg-elevated/70 p-3.5">
            <div>
              <div className="text-xs font-semibold text-ink">
                1. Automated Signal &amp; Export Calibration
              </div>
              <p className="mt-0.5 text-xs text-muted">
                Verifies intervals, amplitudes, limb-lead identities, continuity, DPI, grid spacing,
                and calibration pulses.
              </p>
            </div>
            <span className="status-pill" data-status={v.automated_numerical_status}>
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{v.automated_numerical_status}</span>
            </span>
          </div>

          <div className="flex items-start justify-between gap-3 rounded-xl border border-hairline bg-elevated/70 p-3.5">
            <div>
              <div className="text-xs font-semibold text-ink">
                2. Clinical Morphology &amp; Educational Fidelity
              </div>
              <p className="mt-0.5 text-xs text-muted">
                Subjective ECG contour realism cannot be certified by software metrics alone;
                requires qualified clinician review.
              </p>
            </div>
            <span className="status-pill" data-status="HUMAN REVIEW REQUIRED">
              <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{v.clinical_morphology_status}</span>
            </span>
          </div>
        </div>
      </div>

      {/* Measured vs Expected Signal Table */}
      <div className="lumin-card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-ink">
              Independent Signal Measurements vs. Targets
            </h2>
            <p className="text-xs text-muted">
              Click any metric row to inspect its exact independent DSP algorithm and supporting
              evidence.
            </p>
          </div>
          <span className="font-mono text-xs text-muted">
            Selected QTc formula: <strong className="text-ink">{v.qt_correction_selected}</strong>
          </span>
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-label="Independent signal validation metrics table"
          className="table-wrapper"
        >
          <table>
            <thead>
              <tr>
                <th scope="col">Metric</th>
                <th scope="col">Target</th>
                <th scope="col">Measured</th>
                <th scope="col">Units</th>
                <th scope="col">Tolerance</th>
                <th scope="col">Status</th>
                <th scope="col">Inspect</th>
              </tr>
            </thead>
            <tbody>
              {metricEntries.map(([key, row]) => {
                const isOpen = expandedMetric === key;
                return (
                  <tr
                    key={key}
                    onClick={() => setExpandedMetric(isOpen ? null : key)}
                    className="cursor-pointer"
                  >
                    <th scope="row">
                      <div>{row.name}</div>
                      {isOpen ? (
                        <div className="mt-2 rounded-lg border border-hairline bg-elevated p-2.5 text-xs font-normal leading-relaxed text-muted">
                          <div>
                            <strong className="text-ink">Measurement Method:</strong> {row.method}
                          </div>
                          {row.evidence ? (
                            <div className="mt-1 font-mono text-[11px] text-ink/90">
                              Evidence: {row.evidence}
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </th>
                    <td className="font-mono text-muted">{formatCellValue(row.target)}</td>
                    <td className="font-mono font-semibold text-ink">
                      {formatCellValue(row.measured)}
                    </td>
                    <td className="font-mono text-muted">{row.unit}</td>
                    <td className="font-mono text-muted">{row.tolerance}</td>
                    <td>
                      <span className="status-pill" data-status={row.status}>
                        {row.status}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-label={`Inspect measurement method for ${row.name}`}
                        className="inline-flex items-center gap-1 rounded-full border border-hairline px-2 py-0.5 text-[11px] text-muted hover:text-ink"
                      >
                        <ChevronDown
                          className={`h-3 w-3 transition-transform ${isOpen ? "rotate-180" : ""}`}
                        />
                        <span>{isOpen ? "Hide" : "How"}</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Limb-Lead Consistency Residuals & Export Calibration Checks */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="lumin-card flex flex-col gap-3 p-5">
          <div>
            <h2 className="text-base font-semibold text-ink">
              Limb-Lead Algebraic Consistency Residuals
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Derived strictly from shared electrode potentials (RA, LA, LL). Proves mathematical
              consistency (&lt; 1e-9 mV), not clinical validity.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-2.5 font-mono text-xs">
            {[
              ["Einthoven |II - (I + III)|", identities.einthoven_max_residual_mv],
              ["aVR |aVR + (I + II)/2|", identities.avr_max_residual_mv],
              ["aVL |aVL - (I - III)/2|", identities.avl_max_residual_mv],
              ["aVF |aVF - (II + III)/2|", identities.avf_max_residual_mv],
              ["Goldberger |aVR + aVL + aVF|", identities.augmented_sum_max_residual_mv],
              ["Max Augmented Residual", identities.augmented_max_residual_mv],
            ].map(([label, val]) => (
              <div key={String(label)} className="rounded-xl border border-hairline bg-elevated/70 p-3">
                <div className="font-sans text-[11px] text-muted">{String(label)}</div>
                <div className="mt-1 text-sm font-semibold text-pass">
                  {formatCellValue(val)} mV
                </div>
              </div>
            ))}
          </div>

          {v.boundary_alignment ? (
            <div className="mt-1 rounded-xl border border-hairline bg-elevated/60 p-3.5 text-xs">
              <div className="font-semibold text-ink">Column Join &amp; Beat Boundary Policy</div>
              <p className="mt-1 leading-relaxed text-muted">{v.boundary_alignment.policy_note}</p>
              <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] text-ink">
                <span>Beats/col: {v.boundary_alignment.beats_per_column_exact}</span>
                <span>
                  Internal joins RMS: {v.boundary_alignment.max_internal_join_rms_mv.toFixed(6)} mV
                </span>
                <span>
                  Phase offset: {(v.boundary_alignment.phase_offset_s * 1000).toFixed(1)} ms
                </span>
              </div>
            </div>
          ) : null}
        </div>

        <div className="lumin-card flex flex-col gap-3 p-5">
          <div>
            <h2 className="text-base font-semibold text-ink">
              Independent Export PNG Calibration Audit
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Measured directly from rendered 300 DPI PNG pixels &amp; metadata via Pillow + NumPy.
            </p>
          </div>
          <div tabIndex={0} role="region" aria-label="PNG export calibration table" className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th scope="col">Check</th>
                  <th scope="col">Measured Evidence</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {imageChecks.map(([key, chk]) => {
                  const summaryObj: Record<string, unknown> = {};
                  for (const [ck, cv] of Object.entries(chk)) {
                    if (
                      ck.startsWith("measured") ||
                      ck === "rows_detected" ||
                      ck === "empty_regions" ||
                      ck === "colliding_leads" ||
                      ck === "top_edge_ink_px"
                    ) {
                      summaryObj[ck] = cv;
                    }
                  }
                  return (
                    <tr key={key}>
                      <th scope="row" className="font-mono text-xs">
                        {key}
                      </th>
                      <td className="font-mono text-xs text-muted">
                        {formatCellValue(summaryObj)}
                      </td>
                      <td>
                        <span className="status-pill" data-status={chk.status}>
                          {chk.status}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Annotated Technical Evidence Image */}
      <div className="lumin-card flex flex-col gap-3 p-5">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Annotated Technical Measurement Evidence
          </h2>
          <p className="text-xs text-muted">
            Rendered at 300 DPI with independent signal-derived landmarks overlaid onto the
            physically calibrated ECG grid.
          </p>
        </div>
        <div className="ecg-paper-surface overflow-hidden rounded-xl border border-hairline p-2">
          <img
            src={run.urls.annotated_png}
            alt={`Annotated technical validation evidence for ${v.pattern_id}`}
            className="block h-auto w-full"
          />
        </div>
      </div>

      {/* Morphology Checklist + Limitations & Reproducibility */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="lumin-card flex flex-col gap-3 p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-ink">
              Clinical Morphology Review Checklist
            </h2>
            <span className="status-pill" data-status="HUMAN REVIEW REQUIRED">
              HUMAN REVIEW REQUIRED
            </span>
          </div>
          <p className="text-xs text-muted">
            These subjective features cannot be certified by automated numerical intervals alone.
          </p>
          <ul className="flex flex-col gap-2.5">
            {v.morphology_review_checklist.map((item) => (
              <li
                key={item.id}
                className="rounded-xl border border-hairline bg-elevated/60 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-ink">{item.id}</span>
                  <span className="status-pill" data-status="HUMAN REVIEW REQUIRED">
                    {item.status}
                  </span>
                </div>
                <div className="mt-1 font-medium text-ink">{item.criterion}</div>
                <div className="mt-1 text-muted">{item.rationale}</div>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex flex-col gap-5">
          <div className="lumin-card flex flex-col gap-2.5 p-5">
            <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
              <Info className="h-4 w-4 text-muted" aria-hidden="true" />
              <span>Known Modeling &amp; Validation Limitations</span>
            </h2>
            <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-muted">
              {v.known_limitations.map((lim, idx) => (
                <li key={idx}>{lim}</li>
              ))}
            </ul>
          </div>

          <div className="lumin-card flex flex-col gap-2.5 p-5">
            <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
              <CheckCircle2 className="h-4 w-4 text-muted" aria-hidden="true" />
              <span>Reproducibility &amp; Provenance</span>
            </h2>
            <dl className="grid grid-cols-2 gap-2 font-mono text-xs">
              <div className="rounded-xl border border-hairline bg-elevated/60 p-2.5">
                <dt className="font-sans text-[11px] text-muted">Run ID</dt>
                <dd className="mt-0.5 text-ink">{run.run_id}</dd>
              </div>
              <div className="rounded-xl border border-hairline bg-elevated/60 p-2.5">
                <dt className="font-sans text-[11px] text-muted">Software Version</dt>
                <dd className="mt-0.5 text-ink">CardioTrace v{run.software_version}</dd>
              </div>
              <div className="rounded-xl border border-hairline bg-elevated/60 p-2.5">
                <dt className="font-sans text-[11px] text-muted">Sampling &amp; Seed</dt>
                <dd className="mt-0.5 text-ink">
                  {run.signal_meta.sampling_rate_hz} Hz · seed {run.configuration.seed}
                </dd>
              </div>
              <div className="rounded-xl border border-hairline bg-elevated/60 p-2.5">
                <dt className="font-sans text-[11px] text-muted">Clean PNG SHA-256</dt>
                <dd className="mt-0.5 truncate text-ink" title={run.clean_png_sha256}>
                  {run.clean_png_sha256.slice(0, 16)}…
                </dd>
              </div>
            </dl>
            <div className="flex items-center gap-2 rounded-xl border border-review/30 bg-review/10 px-3 py-2 text-[11px] text-ink">
              <AlertCircle className="h-4 w-4 flex-none text-review" aria-hidden="true" />
              <span>
                Educational research prototype only — not clinically validated or cleared for
                diagnostic use.
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
