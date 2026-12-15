import type { EcgPageGeometry } from "../types/ecg";

export interface SignalPoint {
  /** Normalized image coordinates in [0, 1] relative to the 300 DPI PNG */
  normX: number;
  normY: number;
  /** Natural 300 DPI image pixel coordinates */
  pxX: number;
  pxY: number;
  /** Physical grid coordinates (mm from grid bottom-left) */
  gridXmm: number;
  gridYmm: number;
  /** Physical signal time in seconds relative to t=0 trace start */
  timeS: number;
  /** Nearest ECG row index (0..3) and voltage (mV) relative to that row's 0 mV baseline */
  rowIndex: number;
  leadLabel: string;
  voltageMv: number;
}

export interface CaliperMeasurement {
  pointA: SignalPoint;
  pointB: SignalPoint;
  deltaTimeMs: number;
  signedDeltaTimeMs: number;
  deltaVoltageMv: number;
  signedDeltaVoltageMv: number;
  deltaXmm: number;
  deltaYmm: number;
  equivalentHrBpm: number | null;
}

/**
 * Convert a pointer client coordinate over the rendered ECG image element back into
 * exact physical 300 DPI PNG coordinates, millimeters, seconds, and millivolts.
 *
 * Works identically at any CSS layout size, zoom level, or pan offset because
 * `imgElement.getBoundingClientRect()` already incorporates active CSS transforms.
 */
export function clientPointToSignalPoint(
  clientX: number,
  clientY: number,
  imgRect: DOMRect,
  geom: EcgPageGeometry,
): SignalPoint {
  const normX = Math.max(0, Math.min(1, (clientX - imgRect.left) / Math.max(1, imgRect.width)));
  const normY = Math.max(0, Math.min(1, (clientY - imgRect.top) / Math.max(1, imgRect.height)));

  const pxX = normX * geom.page_width_px;
  const pxY = normY * geom.page_height_px;

  const pageXmm = pxX / geom.px_per_mm;
  const pageYmm = geom.page_height_mm - pxY / geom.px_per_mm;

  const gridXmm = pageXmm - geom.grid_left_mm;
  const gridYmm = pageYmm - geom.grid_bottom_mm;

  const timeS = (gridXmm - geom.trace_start_x_mm) / geom.paper_speed_mm_per_s;

  // Identify nearest ECG row baseline
  let rowIndex = 0;
  let minDist = Infinity;
  geom.row_baselines_mm.forEach((baseY, idx) => {
    const d = Math.abs(gridYmm - baseY);
    if (d < minDist) {
      minDist = d;
      rowIndex = idx;
    }
  });

  const voltageMv = (gridYmm - geom.row_baselines_mm[rowIndex]) / geom.gain_mm_per_mv;

  let leadLabel = "Cal";
  if (timeS >= 0 && timeS <= geom.rhythm_duration_s) {
    if (rowIndex === 3) {
      leadLabel = `${geom.rhythm_lead} (Rhythm)`;
    } else {
      const colIdx = Math.max(
        0,
        Math.min(geom.num_columns - 1, Math.floor(timeS / geom.column_duration_s)),
      );
      leadLabel = geom.layout_rows[rowIndex]?.[colIdx] ?? `Row ${rowIndex + 1}`;
    }
  }

  return {
    normX,
    normY,
    pxX,
    pxY,
    gridXmm,
    gridYmm,
    timeS,
    rowIndex,
    leadLabel,
    voltageMv,
  };
}

export function computeCaliperMeasurement(
  pointA: SignalPoint,
  pointB: SignalPoint,
  geom: EcgPageGeometry,
): CaliperMeasurement {
  const deltaXmm = pointB.gridXmm - pointA.gridXmm;
  const deltaYmm = pointB.gridYmm - pointA.gridYmm;

  const signedDeltaTimeMs = (deltaXmm / geom.paper_speed_mm_per_s) * 1000.0;
  const deltaTimeMs = Math.abs(signedDeltaTimeMs);

  const signedDeltaVoltageMv = deltaYmm / geom.gain_mm_per_mv;
  const deltaVoltageMv = Math.abs(signedDeltaVoltageMv);

  const equivalentHrBpm = deltaTimeMs >= 160.0 ? 60_000.0 / deltaTimeMs : null;

  return {
    pointA,
    pointB,
    deltaTimeMs,
    signedDeltaTimeMs,
    deltaVoltageMv,
    signedDeltaVoltageMv,
    deltaXmm: Math.abs(deltaXmm),
    deltaYmm: Math.abs(deltaYmm),
    equivalentHrBpm,
  };
}
