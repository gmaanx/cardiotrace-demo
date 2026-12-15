import { useCallback, useEffect, useRef, useState } from "react";
import { HeaderBar } from "./components/HeaderBar";
import { PatternsPage } from "./components/PatternsPage";
import { SimulatorPage } from "./components/SimulatorPage";
import { ValidationPage } from "./components/ValidationPage";
import { cardioApi } from "./services/api";
import type {
  GenerateRequestPayload,
  GenerateRunResponse,
  PatternCatalogItem,
  SimulationConfig,
  WorkspaceTab,
} from "./types/ecg";

const TAB_ORDER: WorkspaceTab[] = ["simulator", "patterns", "validation"];

function configToFormPayload(cfg: SimulationConfig): GenerateRequestPayload {
  return {
    pattern_id: cfg.pattern_id,
    heart_rate_bpm: cfg.heart_rate_bpm,
    pr_interval_ms: cfg.pr_interval_ms,
    qrs_duration_ms: cfg.qrs_duration_ms,
    qtc_ms: cfg.qtc_ms,
    qt_correction: cfg.qt_correction,
    electrical_axis_deg: cfg.electrical_axis_deg,
    sampling_rate_hz: cfg.sampling_rate_hz,
    seed: cfg.seed,
    advanced: {
      p_duration_ms: cfg.advanced.p_duration_ms,
      p_amplitude_mv: cfg.advanced.p_amplitude_mv,
      qrs_amplitude_scale: cfg.advanced.qrs_amplitude_scale,
      terminal_vector_amplitude_mv: cfg.advanced.terminal_vector_amplitude_mv,
      terminal_vector_angle_deg: cfg.advanced.terminal_vector_angle_deg,
      st_displacement_mv: cfg.advanced.st_displacement_mv,
      t_amplitude_mv: cfg.advanced.t_amplitude_mv,
      variability_enabled: cfg.advanced.variability_enabled,
      rr_variability_ms: cfg.advanced.rr_variability_ms,
      noise_rms_mv: cfg.advanced.noise_rms_mv,
    },
  };
}

const DEFAULT_NORMAL_FORM: GenerateRequestPayload = {
  pattern_id: "normal-sinus",
  heart_rate_bpm: 75,
  pr_interval_ms: 160,
  qrs_duration_ms: 90,
  qtc_ms: 420,
  qt_correction: "bazett",
  electrical_axis_deg: 45,
  sampling_rate_hz: 1000,
  seed: 42,
  advanced: {
    p_duration_ms: 90,
    p_amplitude_mv: 0.16,
    qrs_amplitude_scale: 1.0,
    terminal_vector_amplitude_mv: 0.14,
    terminal_vector_angle_deg: -152,
    st_displacement_mv: 0.0,
    t_amplitude_mv: 0.34,
    variability_enabled: false,
    rr_variability_ms: 0,
    noise_rms_mv: 0,
  },
};

export function App() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("simulator");
  const [navDir, setNavDir] = useState<"forward" | "backward">("forward");
  const [patterns, setPatterns] = useState<PatternCatalogItem[]>([]);
  const [formState, setFormState] = useState<GenerateRequestPayload>(DEFAULT_NORMAL_FORM);
  const [lastRun, setLastRun] = useState<GenerateRunResponse | null>(null);
  const [generating, setGenerating] = useState<boolean>(false);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);

  const requestSeqRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);

  const runGenerate = useCallback(async (payload: GenerateRequestPayload) => {
    const seq = ++requestSeqRef.current;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setGenerating(true);
    setGenerationError(null);

    try {
      const res = await cardioApi.generate(payload, controller.signal);
      if (seq !== requestSeqRef.current) return;
      setLastRun(res);
    } catch (err) {
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setGenerationError(err instanceof Error ? err.message : "ECG generation failed");
    } finally {
      if (seq === requestSeqRef.current) {
        setGenerating(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const list = await cardioApi.listPatterns(controller.signal);
        if (controller.signal.aborted) return;
        setPatterns(list);
        const initialPreset =
          list.find((p) => p.metadata.pattern_id === "normal-sinus") ?? list[0];
        if (initialPreset) {
          const initialPayload = configToFormPayload(initialPreset.default_config);
          setFormState(initialPayload);
          await runGenerate(initialPayload);
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        setBootstrapError(
          err instanceof Error ? err.message : "Could not connect to CardioTrace backend API",
        );
      }
    })();
    return () => controller.abort();
  }, [runGenerate]);

  const handleSelectTab = (next: WorkspaceTab) => {
    if (next === activeTab) return;
    const prevIdx = TAB_ORDER.indexOf(activeTab);
    const nextIdx = TAB_ORDER.indexOf(next);
    setNavDir(nextIdx >= prevIdx ? "forward" : "backward");
    setActiveTab(next);
  };

  const handleSelectPatternPreset = (patternId: string) => {
    const found = patterns.find((p) => p.metadata.pattern_id === patternId);
    if (!found) return;
    const nextPayload = configToFormPayload(found.default_config);
    setFormState(nextPayload);
    void runGenerate(nextPayload);
  };

  const handleLoadFromPatternsPage = (patternId: string) => {
    handleSelectPatternPreset(patternId);
    handleSelectTab("simulator");
  };

  const handleResetPreset = () => {
    const found = patterns.find((p) => p.metadata.pattern_id === formState.pattern_id);
    if (!found) return;
    const resetPayload = configToFormPayload(found.default_config);
    setFormState(resetPayload);
    void runGenerate(resetPayload);
  };

  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-ink">
      <HeaderBar
        activeTab={activeTab}
        onSelectTab={handleSelectTab}
        automatedStatus={lastRun?.validation.automated_numerical_status}
      />

      <main className="lumin-frame flex-1 py-5">
        {bootstrapError ? (
          <div className="lumin-card border-fail/40 bg-fail/10 p-5 text-sm text-fail">
            <strong>Backend connection error:</strong> {bootstrapError}. Ensure the FastAPI server
            is running on <code className="font-mono">http://127.0.0.1:8000</code>.
          </div>
        ) : (
          <div
            key={activeTab}
            className={navDir === "forward" ? "page-enter-forward" : "page-enter-backward"}
          >
            {activeTab === "simulator" ? (
              <SimulatorPage
                patterns={patterns}
                formState={formState}
                onChangeForm={setFormState}
                onSelectPatternPreset={handleSelectPatternPreset}
                onResetPreset={handleResetPreset}
                onGenerate={() => void runGenerate(formState)}
                generating={generating}
                generationError={generationError}
                lastRun={lastRun}
                onOpenValidation={() => handleSelectTab("validation")}
              />
            ) : activeTab === "patterns" ? (
              <PatternsPage
                patterns={patterns}
                activePatternId={formState.pattern_id}
                onLoadPreset={handleLoadFromPatternsPage}
              />
            ) : (
              <ValidationPage run={lastRun} />
            )}
          </div>
        )}
      </main>

      <footer className="border-t border-hairline py-4 text-xs text-muted">
        <div className="lumin-frame flex flex-wrap items-center justify-between gap-2">
          <span>
            CardioTrace ECG Simulation Studio (Demo Edition) · Educational Prototype (Not For
            Clinical Diagnosis)
          </span>
          <span className="font-mono">25 mm/s · 10 mm/mV · 1000 Hz · Local Execution</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
