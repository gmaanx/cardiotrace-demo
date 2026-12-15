import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type MouseEvent,
  type PointerEvent,
  type WheelEvent,
} from "react";
import {
  Download,
  Eye,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Hand,
  Maximize2,
  Minimize2,
  RotateCcw,
  Ruler,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { triggerFileDownload } from "../services/api";
import type { GenerateRunResponse } from "../types/ecg";
import {
  clientPointToSignalPoint,
  computeCaliperMeasurement,
  type CaliperMeasurement,
  type SignalPoint,
} from "../utils/caliper";
import { WaterButton } from "./ui/WaterButton";

interface EcgViewerProps {
  run: GenerateRunResponse;
  onDownloadError?: (msg: string) => void;
}

type ViewMode = "clean" | "annotated";
type ToolMode = "pan" | "caliper";

export function EcgViewer({ run, onDownloadError }: EcgViewerProps) {
  const [viewMode, setViewMode] = useState<ViewMode>("clean");
  const [toolMode, setToolMode] = useState<ToolMode>("pan");
  const [zoom, setZoom] = useState<number>(1.0);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDraggingPan, setIsDraggingPan] = useState(false);
  const panStartRef = useRef<{ x: number; y: number; panX: number; panY: number } | null>(null);

  const [pointA, setPointA] = useState<SignalPoint | null>(null);
  const [pointB, setPointB] = useState<SignalPoint | null>(null);
  const [isDraggingCaliper, setIsDraggingCaliper] = useState(false);
  const [hoverPoint, setHoverPoint] = useState<SignalPoint | null>(null);

  const [fullscreenOpen, setFullscreenOpen] = useState(false);
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const fsImgRef = useRef<HTMLImageElement | null>(null);

  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);

  // Clear calipers when switching to a brand new run so points match current geometry
  useEffect(() => {
    setPointA(null);
    setPointB(null);
  }, [run.run_id]);

  // Synchronize native <dialog> modal open/close state cleanly
  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (fullscreenOpen && !dlg.open) {
      dlg.showModal();
    } else if (!fullscreenOpen && dlg.open) {
      dlg.close();
    }
  }, [fullscreenOpen]);

  const activeImgSrc = viewMode === "annotated" ? run.urls.annotated_png : run.urls.clean_png;
  const measurement: CaliperMeasurement | null =
    pointA && pointB ? computeCaliperMeasurement(pointA, pointB, run.page_geometry) : null;

  const adjustZoom = useCallback((delta: number) => {
    setZoom((prev) => {
      const next = Math.max(0.75, Math.min(4.0, Number((prev + delta).toFixed(2))));
      if (next <= 1.0) setPan({ x: 0, y: 0 });
      return next;
    });
  }, []);

  const resetView = useCallback(() => {
    setZoom(1.0);
    setPan({ x: 0, y: 0 });
  }, []);

  const clearCalipers = useCallback(() => {
    setPointA(null);
    setPointB(null);
    setIsDraggingCaliper(false);
  }, []);

  const handleWheel = (ev: WheelEvent<HTMLDivElement>) => {
    if (!ev.ctrlKey && !ev.metaKey && Math.abs(ev.deltaY) < 4) return;
    if (ev.ctrlKey || ev.metaKey) {
      ev.preventDefault();
      adjustZoom(ev.deltaY < 0 ? 0.25 : -0.25);
    }
  };

  const getActiveImg = (inModal: boolean): HTMLImageElement | null =>
    inModal ? fsImgRef.current : imgRef.current;

  const handlePointerDown = (ev: PointerEvent<HTMLDivElement>, inModal: boolean) => {
    if (ev.button !== 0) return;
    const imgEl = getActiveImg(inModal);
    if (!imgEl) return;

    if (toolMode === "caliper") {
      ev.preventDefault();
      const rect = imgEl.getBoundingClientRect();
      if (
        ev.clientX < rect.left ||
        ev.clientX > rect.right ||
        ev.clientY < rect.top ||
        ev.clientY > rect.bottom
      ) {
        return;
      }
      const pt = clientPointToSignalPoint(ev.clientX, ev.clientY, rect, run.page_geometry);
      setPointA(pt);
      setPointB(pt);
      setIsDraggingCaliper(true);
      ev.currentTarget.setPointerCapture(ev.pointerId);
      return;
    }

    if (zoom > 1.0) {
      ev.preventDefault();
      setIsDraggingPan(true);
      panStartRef.current = { x: ev.clientX, y: ev.clientY, panX: pan.x, panY: pan.y };
      ev.currentTarget.setPointerCapture(ev.pointerId);
    }
  };

  const handlePointerMove = (ev: PointerEvent<HTMLDivElement>, inModal: boolean) => {
    const imgEl = getActiveImg(inModal);
    if (imgEl) {
      const rect = imgEl.getBoundingClientRect();
      if (
        ev.clientX >= rect.left &&
        ev.clientX <= rect.right &&
        ev.clientY >= rect.top &&
        ev.clientY <= rect.bottom
      ) {
        const pt = clientPointToSignalPoint(ev.clientX, ev.clientY, rect, run.page_geometry);
        setHoverPoint(pt);
        if (isDraggingCaliper) {
          setPointB(pt);
          return;
        }
      } else {
        setHoverPoint(null);
      }
    }

    if (isDraggingPan && panStartRef.current) {
      const dx = ev.clientX - panStartRef.current.x;
      const dy = ev.clientY - panStartRef.current.y;
      setPan({ x: panStartRef.current.panX + dx, y: panStartRef.current.panY + dy });
    }
  };

  const handlePointerUp = (ev: PointerEvent<HTMLDivElement>) => {
    if (isDraggingCaliper) {
      setIsDraggingCaliper(false);
    }
    if (isDraggingPan) {
      setIsDraggingPan(false);
      panStartRef.current = null;
    }
    if (ev.currentTarget.hasPointerCapture(ev.pointerId)) {
      ev.currentTarget.releasePointerCapture(ev.pointerId);
    }
  };

  const handleDownload = async (key: string, url: string, fallbackName: string) => {
    setDownloadingKey(key);
    try {
      await triggerFileDownload(url, fallbackName);
    } catch (err) {
      onDownloadError?.(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloadingKey(null);
    }
  };

  const renderCanvasStage = (inModal: boolean) => (
    <div
      data-testid={inModal ? "ecg-stage-fullscreen" : "ecg-stage"}
      onWheel={handleWheel}
      onPointerDown={(ev) => handlePointerDown(ev, inModal)}
      onPointerMove={(ev) => handlePointerMove(ev, inModal)}
      onPointerUp={handlePointerUp}
      onPointerLeave={() => setHoverPoint(null)}
      className={`ecg-paper-surface relative select-none overflow-hidden rounded-2xl border border-hairline ${
        inModal ? "h-[76dvh]" : "min-h-[360px] w-full"
      } ${
        toolMode === "caliper"
          ? "cursor-crosshair"
          : zoom > 1.0
            ? isDraggingPan
              ? "cursor-grabbing"
              : "cursor-grab"
            : "cursor-default"
      }`}
    >
      <div
        className="flex h-full w-full items-center justify-center p-2"
        style={{
          transform: `translate3d(${pan.x}px, ${pan.y}px, 0) scale(${zoom})`,
          transformOrigin: "center center",
        }}
      >
        <div className="relative inline-block max-w-full">
          <img
            ref={inModal ? fsImgRef : imgRef}
            src={activeImgSrc}
            alt={
              viewMode === "annotated"
                ? `Annotated technical review 12-lead ECG for ${run.configuration.pattern_id}`
                : `Clean calibrated 12-lead textbook ECG for ${run.configuration.pattern_id}`
            }
            draggable={false}
            data-testid={inModal ? "ecg-image-fullscreen" : "ecg-image"}
            className="block h-auto max-w-full select-none"
          />

          {/* Signal-space digital caliper SVG overlay anchored in normalized image % */}
          {pointA && pointB ? (
            <svg
              aria-hidden="true"
              viewBox="0 0 1000 1000"
              preserveAspectRatio="none"
              className="pointer-events-none absolute inset-0 h-full w-full"
            >
              {/* Vertical time reference hairlines */}
              <line
                x1={pointA.normX * 1000}
                y1={0}
                x2={pointA.normX * 1000}
                y2={1000}
                stroke="#1B5E8A"
                strokeWidth="1.4"
                strokeDasharray="6 4"
                vectorEffect="non-scaling-stroke"
              />
              <line
                x1={pointB.normX * 1000}
                y1={0}
                x2={pointB.normX * 1000}
                y2={1000}
                stroke="#B4232C"
                strokeWidth="1.4"
                strokeDasharray="6 4"
                vectorEffect="non-scaling-stroke"
              />
              {/* Horizontal voltage guides */}
              <line
                x1={Math.min(pointA.normX, pointB.normX) * 1000}
                y1={pointA.normY * 1000}
                x2={Math.max(pointA.normX, pointB.normX) * 1000}
                y2={pointA.normY * 1000}
                stroke="#1B5E8A"
                strokeWidth="1.4"
                vectorEffect="non-scaling-stroke"
              />
              <line
                x1={pointB.normX * 1000}
                y1={pointA.normY * 1000}
                x2={pointB.normX * 1000}
                y2={pointB.normY * 1000}
                stroke="#B4232C"
                strokeWidth="1.4"
                vectorEffect="non-scaling-stroke"
              />
            </svg>
          ) : null}
        </div>
      </div>

      {/* Live cursor coordinate telemetry chip */}
      {hoverPoint ? (
        <div className="pointer-events-none absolute bottom-2.5 left-3 rounded-full border border-neutral-300 bg-white/95 px-3 py-1 font-mono text-[11px] font-medium text-neutral-900 shadow-sm">
          <span>{hoverPoint.leadLabel}</span>
          <span className="mx-1.5 text-neutral-400">·</span>
          <span>t = {hoverPoint.timeS.toFixed(3)} s</span>
          <span className="mx-1.5 text-neutral-400">·</span>
          <span>
            {hoverPoint.voltageMv >= 0 ? "+" : ""}
            {hoverPoint.voltageMv.toFixed(2)} mV
          </span>
        </div>
      ) : null}
    </div>
  );

  return (
    <div className="lumin-card flex flex-col gap-3 p-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        {/* Clean vs Annotated Toggle */}
        <div
          role="group"
          aria-label="ECG rendering mode"
          className="inline-flex items-center rounded-full border border-hairline bg-elevated p-0.5"
        >
          <button
            type="button"
            id="toggle-clean-mode"
            onClick={() => setViewMode("clean")}
            aria-pressed={viewMode === "clean"}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
              viewMode === "clean"
                ? "lumin-seg-active"
                : "text-muted hover:text-ink"
            }`}
          >
            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Clean Textbook</span>
          </button>
          <button
            type="button"
            id="toggle-annotated-mode"
            onClick={() => setViewMode("annotated")}
            aria-pressed={viewMode === "annotated"}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
              viewMode === "annotated"
                ? "lumin-seg-active"
                : "text-muted hover:text-ink"
            }`}
          >
            <Ruler className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Technical Annotations</span>
          </button>
        </div>

        {/* Interaction Controls: Pan / Caliper / Zoom / Fullscreen */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            id="tool-pan-btn"
            onClick={() => setToolMode("pan")}
            aria-pressed={toolMode === "pan"}
            title="Pan and inspect ECG"
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium ${
              toolMode === "pan"
                ? "border-ink bg-elevated text-ink"
                : "border-hairline bg-panel text-muted hover:text-ink"
            }`}
          >
            <Hand className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Pan</span>
          </button>

          <button
            type="button"
            id="tool-caliper-btn"
            onClick={() => setToolMode(toolMode === "caliper" ? "pan" : "caliper")}
            aria-pressed={toolMode === "caliper"}
            title="Measure physical intervals and voltages directly in signal coordinates"
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold ${
              toolMode === "caliper"
                ? "border-[var(--lumin-lime)] bg-[var(--lumin-lime)] text-[var(--lumin-lime-ink)]"
                : "border-hairline bg-panel text-muted hover:text-ink"
            }`}
          >
            <Ruler className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Digital Calipers</span>
          </button>

          <div className="mx-0.5 hidden h-5 w-px bg-hairline sm:block" aria-hidden="true" />

          <button
            type="button"
            id="zoom-out-btn"
            onClick={() => adjustZoom(-0.25)}
            aria-label="Zoom out"
            title="Zoom out"
            className="lumin-icon-btn !h-8 !w-8"
          >
            <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <span
            data-testid="zoom-level-readout"
            className="min-w-[3.2rem] text-center font-mono text-xs font-semibold text-muted"
          >
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            id="zoom-in-btn"
            onClick={() => adjustZoom(0.25)}
            aria-label="Zoom in"
            title="Zoom in"
            className="lumin-icon-btn !h-8 !w-8"
          >
            <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            id="zoom-reset-btn"
            onClick={resetView}
            aria-label="Reset zoom and pan"
            title="Reset zoom and pan"
            className="lumin-icon-btn !h-8 !w-8"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            id="fullscreen-btn"
            onClick={() => setFullscreenOpen(true)}
            aria-label="Open fullscreen ECG viewer"
            title="Fullscreen viewer"
            className="lumin-icon-btn !h-8 !w-8"
          >
            <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Digital Caliper Signal-Space Readout Bar (fixed height to prevent layout shift mid-drag) */}
      {toolMode === "caliper" || measurement ? (
        <div
          data-testid="caliper-readout"
          className="flex min-h-[2.65rem] items-center justify-between gap-2 overflow-x-auto rounded-xl border border-hairline bg-elevated px-3.5 py-1.5 text-xs whitespace-nowrap"
        >
          {measurement && measurement.deltaTimeMs + measurement.deltaVoltageMv > 0.001 ? (
            <div className="flex items-center gap-4 font-mono">
              <span className="font-sans font-semibold text-ink">Caliper:</span>
              <span>
                <strong className="text-ink" data-testid="caliper-dt-ms">
                  {measurement.deltaTimeMs.toFixed(1)} ms
                </strong>{" "}
                <span className="text-muted">({measurement.deltaXmm.toFixed(2)} mm)</span>
              </span>
              <span>
                <strong className="text-ink" data-testid="caliper-dv-mv">
                  {measurement.signedDeltaVoltageMv >= 0 ? "+" : ""}
                  {measurement.signedDeltaVoltageMv.toFixed(3)} mV
                </strong>{" "}
                <span className="text-muted">(|ΔV| {measurement.deltaVoltageMv.toFixed(3)} mV)</span>
              </span>
              {measurement.equivalentHrBpm ? (
                <span className="text-muted">
                  Rate:{" "}
                  <strong className="text-ink">{measurement.equivalentHrBpm.toFixed(1)} bpm</strong>
                </span>
              ) : null}
              <span className="text-muted">
                {measurement.pointA.leadLabel} → {measurement.pointB.leadLabel}
              </span>
            </div>
          ) : (
            <span className="text-muted">
              Drag across any two ECG points to measure exact physical{" "}
              <strong className="text-ink">ms</strong> and{" "}
              <strong className="text-ink">mV</strong> (25 mm/s, 10 mm/mV, 300 DPI).
            </span>
          )}
          <button
            type="button"
            onClick={clearCalipers}
            disabled={!measurement}
            className={`rounded-full border border-hairline bg-panel px-2.5 py-1 text-[11px] font-medium text-muted hover:text-ink ${
              measurement ? "visible" : "invisible"
            }`}
          >
            Clear
          </button>
        </div>
      ) : null}

      {/* Main White-Paper ECG Stage */}
      {renderCanvasStage(false)}

      {/* Export Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-3">
        <div className="font-mono text-[11px] text-muted">
          25 mm/s · 10 mm/mV · {run.page_geometry.dpi} DPI ({run.page_geometry.page_width_px}×
          {run.page_geometry.page_height_px} px) · Run {run.run_id}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <WaterButton
            id="export-png-btn"
            tone="ghost"
            disabled={downloadingKey !== null}
            onClick={() =>
              void handleDownload(
                "png",
                activeImgSrc,
                `cardiotrace_${run.configuration.pattern_id}_${viewMode}.png`,
              )
            }
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{downloadingKey === "png" ? "Saving..." : `Export ${viewMode === "annotated" ? "Annotated" : "Clean"} PNG`}</span>
          </WaterButton>

          <WaterButton
            id="export-csv-btn"
            tone="ghost"
            disabled={downloadingKey !== null}
            onClick={() =>
              void handleDownload(
                "csv",
                run.urls.waveforms_csv,
                `cardiotrace_${run.configuration.pattern_id}_waveforms.csv`,
              )
            }
          >
            <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Export CSV</span>
          </WaterButton>

          <WaterButton
            id="export-json-btn"
            tone="ghost"
            disabled={downloadingKey !== null}
            onClick={() =>
              void handleDownload(
                "json",
                run.urls.bundle_json,
                `cardiotrace_${run.configuration.pattern_id}_bundle.json`,
              )
            }
          >
            <FileCode2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Export JSON</span>
          </WaterButton>

          <WaterButton
            id="export-report-btn"
            tone="black"
            disabled={downloadingKey !== null}
            onClick={() =>
              void handleDownload(
                "report",
                run.urls.report_md,
                `cardiotrace_${run.configuration.pattern_id}_validation_report.md`,
              )
            }
          >
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Validation Report</span>
          </WaterButton>
        </div>
      </div>

      {/* Native Fullscreen Inspection Dialog */}
      <dialog
        ref={dialogRef}
        className="ecg-fullscreen-dialog"
        onClose={() => setFullscreenOpen(false)}
        aria-label="Fullscreen 12-lead ECG inspection"
      >
        <div className="flex items-center justify-between border-b border-hairline px-4 py-3">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-ink">
              Fullscreen ECG Inspection — {run.configuration.pattern_id}
            </h2>
            <span className="font-mono text-xs text-muted">
              {Math.round(zoom * 100)}% · {toolMode === "caliper" ? "Calipers Active" : "Pan Mode"}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setToolMode(toolMode === "caliper" ? "pan" : "caliper")}
              className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                toolMode === "caliper"
                  ? "border-[var(--lumin-lime)] bg-[var(--lumin-lime)] text-[var(--lumin-lime-ink)]"
                  : "border-hairline bg-elevated text-ink"
              }`}
            >
              Calipers
            </button>
            <button
              type="button"
              onClick={() => adjustZoom(-0.25)}
              aria-label="Zoom out fullscreen"
              className="lumin-icon-btn !h-8 !w-8"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => adjustZoom(0.25)}
              aria-label="Zoom in fullscreen"
              className="lumin-icon-btn !h-8 !w-8"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={resetView}
              aria-label="Reset fullscreen view"
              className="lumin-icon-btn !h-8 !w-8"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              id="close-fullscreen-btn"
              onClick={() => setFullscreenOpen(false)}
              aria-label="Close fullscreen viewer"
              className="lumin-icon-btn !h-8 !w-8"
            >
              <Minimize2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
        <div className="p-3">
          {measurement && measurement.deltaTimeMs + measurement.deltaVoltageMv > 0.001 ? (
            <div className="mb-2 flex flex-wrap items-center gap-4 rounded-xl border border-hairline bg-elevated px-3 py-1.5 font-mono text-xs">
              <span>Δt = {measurement.deltaTimeMs.toFixed(1)} ms ({measurement.deltaXmm.toFixed(2)} mm)</span>
              <span>ΔV = {measurement.signedDeltaVoltageMv >= 0 ? "+" : ""}{measurement.signedDeltaVoltageMv.toFixed(3)} mV</span>
              {measurement.equivalentHrBpm ? <span>Rate = {measurement.equivalentHrBpm.toFixed(1)} bpm</span> : null}
            </div>
          ) : null}
          {renderCanvasStage(true)}
        </div>
      </dialog>
    </div>
  );
}
