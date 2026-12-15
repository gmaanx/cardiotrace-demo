import { ArrowRight, CheckCircle2, ClipboardCheck, Layers } from "lucide-react";
import type { PatternCatalogItem } from "../types/ecg";
import { WaterButton } from "./ui/WaterButton";

interface PatternsPageProps {
  patterns: PatternCatalogItem[];
  activePatternId: string;
  onLoadPreset: (patternId: string) => void;
}

export function PatternsPage({ patterns, activePatternId, onLoadPreset }: PatternsPageProps) {
  return (
    <section
      id="panel-patterns"
      role="tabpanel"
      aria-labelledby="nav-tab-patterns"
      className="flex flex-col gap-5"
    >
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">
            Registered ECG Patterns
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">
            This public demonstration edition ships with the Normal Sinus Rhythm reference preset
            registered through CardioTrace&apos;s declarative{" "}
            <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-xs text-ink">
              PatternRegistry
            </code>{" "}
            architecture, allowing additional cardiac rhythm and conduction patterns to be added
            without modifying core synthesis math.
          </p>
        </div>
        <span className="rounded-full border border-hairline bg-panel px-3 py-1 font-mono text-xs text-muted">
          {patterns.length} demo preset implemented
        </span>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        {patterns.map((item) => {
          const { metadata, default_config, measured_summary } = item;
          const isActive = metadata.pattern_id === activePatternId;
          const prec = measured_summary.precordial_r_progression;
          return (
            <article
              key={metadata.pattern_id}
              data-testid={`pattern-card-${metadata.pattern_id}`}
              className="lumin-card flex flex-col gap-4 p-5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[11px] uppercase tracking-wider text-muted">
                    {metadata.category} · {metadata.pattern_id}
                  </span>
                  <h2 className="mt-0.5 text-lg font-semibold text-ink">{metadata.name}</h2>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="status-pill" data-status={item.automated_numerical_status}>
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    <span>Auto: {item.automated_numerical_status}</span>
                  </span>
                  <span className="status-pill" data-status="HUMAN REVIEW REQUIRED">
                    <ClipboardCheck className="h-3 w-3" aria-hidden="true" />
                    <span>HUMAN REVIEW REQUIRED</span>
                  </span>
                </div>
              </div>

              <p className="text-sm leading-relaxed text-muted">{metadata.summary}</p>

              <div className="ecg-paper-surface overflow-hidden rounded-xl border border-hairline p-1.5">
                <img
                  src={item.preview_clean_png_url}
                  alt={`Generated textbook 12-lead ECG preview for ${metadata.name}`}
                  className="block h-auto w-full"
                />
              </div>

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2">
                  <div className="text-[11px] text-muted">Measured HR</div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {measured_summary.heart_rate_bpm.toFixed(1)} bpm
                  </div>
                </div>
                <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2">
                  <div className="text-[11px] text-muted">PR / QRS</div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {measured_summary.pr_interval_ms?.toFixed(0) ?? "—"} / {measured_summary.qrs_duration_ms.toFixed(0)} ms
                  </div>
                </div>
                <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2">
                  <div className="text-[11px] text-muted">QTc ({default_config.qt_correction})</div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {measured_summary.qtc_bazett_ms.toFixed(1)} ms
                  </div>
                </div>
                <div className="rounded-xl border border-hairline bg-elevated/70 px-3 py-2">
                  <div className="text-[11px] text-muted">Precordial R (V1→V6)</div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {prec.V1?.r_mv.toFixed(2)} → {prec.V6?.r_mv.toFixed(2)} mV
                  </div>
                </div>
              </div>

              <details className="lumin-details rounded-xl border border-hairline bg-elevated/50 px-3.5 py-2.5 text-xs">
                <summary className="font-semibold text-ink">
                  Electrophysiology Notes &amp; Documented Modeling Assumptions
                </summary>
                <p className="mt-2 leading-relaxed text-muted">{metadata.educational_notes}</p>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-muted">
                  {metadata.documented_assumptions.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </details>

              <div className="mt-auto flex items-center justify-between gap-3 border-t border-hairline pt-3">
                <span className="text-xs text-muted">
                  {isActive ? "Currently loaded in Simulator" : "Educational prototype preset"}
                </span>
                <WaterButton
                  id={`load-preset-${metadata.pattern_id}`}
                  tone={isActive ? "black" : "lime"}
                  onClick={() => onLoadPreset(metadata.pattern_id)}
                >
                  <span>Load in Simulator</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </WaterButton>
              </div>
            </article>
          );
        })}

        {/* Extensibility Overview Card (Honest scope description, zero fake/placeholder patterns) */}
        <aside className="lumin-card flex h-fit flex-col gap-3.5 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Layers className="h-4 w-4 text-muted" aria-hidden="true" />
            <span>Pattern Registry Architecture</span>
          </div>
          <p className="text-xs leading-relaxed text-muted">
            Each pattern is declared purely as validated 3D cardiac dipole phase parameters
            (<code className="font-mono text-ink">DipoleComponentSpec</code> +{" "}
            <code className="font-mono text-ink">SimulationConfig</code>), keeping clinical
            pattern definitions decoupled from the electrode projection, Wilson Central Terminal
            math, 300 DPI Matplotlib renderer, and independent validation engine.
          </p>
          <div className="rounded-xl border border-hairline bg-elevated/60 p-3 text-xs">
            <div className="font-semibold text-ink">Interactive Exploration</div>
            <p className="mt-1 leading-relaxed text-muted">
              From the Simulator page, you can adjust heart rate, PR interval, QRS duration, QTc,
              Bazett vs. Fridericia correction, frontal electrical axis, ST displacement, and
              seeded beat variability live—with every change projected consistently across all 12
              leads and re-audited automatically.
            </p>
          </div>
        </aside>
      </div>
    </section>
  );
}
