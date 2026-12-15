export type WorkspaceTab = "simulator" | "patterns" | "validation";

export type QTCorrectionMethod = "bazett" | "fridericia";

export type ValidationStatus = "PASS" | "FAIL" | "HUMAN REVIEW REQUIRED";

export interface MorphologyAdvancedConfig {
  p_duration_ms: number;
  p_amplitude_mv: number;
  p_axis_deg: number;
  qrs_amplitude_scale: number;
  terminal_vector_amplitude_mv: number;
  terminal_vector_angle_deg: number;
  terminal_z_amplitude_mv: number;
  st_displacement_mv: number;
  st_axis_deg: number;
  st_z_mv: number;
  t_amplitude_mv: number;
  t_axis_deg: number;
  t_z_amplitude_mv: number;
  t_asymmetry_alpha: number;
  t_asymmetry_beta: number;
  t_onset_fraction_of_jt: number;
  variability_enabled: boolean;
  rr_variability_ms: number;
  respiratory_amp_mod: number;
  noise_rms_mv: number;
}

export interface SimulationConfig {
  pattern_id: string;
  heart_rate_bpm: number;
  pr_interval_ms: number;
  qrs_duration_ms: number;
  qtc_ms: number;
  qt_correction: QTCorrectionMethod;
  electrical_axis_deg: number;
  sampling_rate_hz: number;
  duration_s: number;
  seed: number;
  preset_reference_axis_deg: number;
  advanced: MorphologyAdvancedConfig;
}

export interface EcgPageGeometry {
  dpi: number;
  page_width_mm: number;
  page_height_mm: number;
  grid_left_mm: number;
  grid_bottom_mm: number;
  grid_width_mm: number;
  grid_height_mm: number;
  paper_speed_mm_per_s: number;
  gain_mm_per_mv: number;
  cal_zone_width_mm: number;
  cal_pulse_start_mm: number;
  cal_pulse_width_mm: number;
  cal_pulse_height_mm: number;
  column_duration_s: number;
  num_columns: number;
  rhythm_duration_s: number;
  rhythm_lead: string;
  row_baselines_mm: [number, number, number, number];
  px_per_mm: number;
  page_width_px: number;
  page_height_px: number;
  column_width_mm: number;
  trace_start_x_mm: number;
  layout_rows: string[][];
}

export interface ValidationMetricRow {
  name: string;
  target: unknown;
  measured: unknown;
  unit: string;
  tolerance: string;
  method: string;
  status: ValidationStatus;
  evidence: string;
}

export interface ImageAuditCheck {
  status: "PASS" | "FAIL";
  [key: string]: unknown;
}

export interface ImageAuditResult {
  file: string;
  is_clean_mode: boolean;
  all_passed: boolean;
  checks: Record<string, ImageAuditCheck>;
}

export interface MorphologyChecklistItem {
  id: string;
  criterion: string;
  status: "HUMAN REVIEW REQUIRED";
  rationale: string;
}

export interface MeasuredSummary {
  analyzed_beat_count: number;
  heart_rate_bpm: number;
  rr_interval_ms: number;
  rr_std_ms: number;
  p_polarity_lead_ii: string;
  p_ii_peak_mv: number;
  p_to_qrs_association_ratio: number;
  pr_interval_ms: number | null;
  qrs_duration_ms: number;
  qrs_duration_std_ms: number;
  lead_ii_r_mv: number;
  frontal_qrs_axis_deg: number;
  qt_interval_ms: number;
  qt_tangent_reference_ms: number;
  qtc_bazett_ms: number;
  qtc_fridericia_ms: number;
  precordial_r_progression: Record<string, { r_mv: number; s_mv: number; r_to_s: number }>;
}

export interface BoundaryAlignmentReport {
  column_duration_s: number;
  boundaries_s: number[];
  internal_joins_s: number[];
  phase_offset_s: number;
  beats_per_column_exact: number;
  exact_whole_beats_per_column: boolean;
  internal_joins_all_isoelectric: boolean;
  outer_edges_all_isoelectric: boolean;
  max_internal_join_rms_mv: number;
  max_outer_edge_rms_mv: number;
  boundary_details: Array<{
    time_s: number;
    kind: string;
    cycle_phase_ms: number;
    isoelectric: boolean;
    spatial_rms_mv: number;
  }>;
  policy_note: string;
}

export interface ValidationPayload {
  pattern_id: string;
  qt_correction_selected: QTCorrectionMethod;
  automated_numerical_status: "PASS" | "FAIL";
  clinical_morphology_status: "HUMAN REVIEW REQUIRED";
  failed_signal_checks: string[];
  failed_image_checks: string[];
  engineering_tolerances_note: string;
  lead_identities: Record<string, number>;
  summary: MeasuredSummary;
  metrics: Record<string, ValidationMetricRow>;
  image_audit: ImageAuditResult | null;
  boundary_alignment: BoundaryAlignmentReport | null;
  morphology_review_checklist: MorphologyChecklistItem[];
  algorithms: Record<string, { method: string; limitations: string }>;
  known_limitations: string[];
}

export interface GenerateRunResponse {
  run_id: string;
  software_version: string;
  configuration: SimulationConfig;
  cycle_budget_ms: Record<string, number>;
  boundary_alignment: BoundaryAlignmentReport;
  page_geometry: EcgPageGeometry;
  signal_meta: {
    sampling_rate_hz: number;
    duration_s: number;
    sample_count: number;
    leads: string[];
  };
  validation: ValidationPayload;
  report_markdown: string;
  urls: {
    clean_png: string;
    annotated_png: string;
    waveforms_csv: string;
    bundle_json: string;
    report_md: string;
  };
  clean_png_sha256: string;
  annotated_png_sha256: string;
}

export interface PatternMetadata {
  pattern_id: string;
  name: string;
  category: string;
  summary: string;
  educational_notes: string;
  review_status: string;
  clinical_targets: Record<string, unknown>;
  documented_assumptions: string[];
  morphology_review_items: string[];
}

export interface PatternCatalogItem {
  metadata: PatternMetadata;
  default_config: SimulationConfig;
  preview_run_id: string;
  preview_clean_png_url: string;
  preview_annotated_png_url: string;
  automated_numerical_status: "PASS" | "FAIL";
  clinical_morphology_status: "HUMAN REVIEW REQUIRED";
  measured_summary: MeasuredSummary;
}

export interface GenerateRequestPayload {
  pattern_id: string;
  heart_rate_bpm: number;
  pr_interval_ms: number;
  qrs_duration_ms: number;
  qtc_ms: number;
  qt_correction: QTCorrectionMethod;
  electrical_axis_deg: number;
  sampling_rate_hz: number;
  seed: number;
  advanced: {
    p_duration_ms: number;
    p_amplitude_mv: number;
    qrs_amplitude_scale: number;
    terminal_vector_amplitude_mv: number;
    terminal_vector_angle_deg: number;
    st_displacement_mv: number;
    t_amplitude_mv: number;
    variability_enabled: boolean;
    rr_variability_ms: number;
    noise_rms_mv: number;
  };
}
