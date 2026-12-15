"""Exact physical millimeter-to-pixel geometry for 300 DPI textbook 12-lead ECG sheets.

Shared between the Matplotlib renderer, the independent PNG calibration auditor,
and the web frontend's signal-space digital calipers.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from cardiotrace import STANDARD_LAYOUT_GRID

MM_PER_INCH: float = 25.4


@dataclass(frozen=True)
class EcgPageGeometry:
    """Physical page dimensions and coordinate transform parameters (US Letter Landscape)."""

    dpi: int = 300
    # US Letter Landscape: exactly 11.0 in x 8.5 in -> 3300 x 2550 px at 300 DPI
    page_width_mm: float = 279.4
    page_height_mm: float = 215.9

    # Grid bounding box in mm from page bottom-left origin
    grid_left_mm: float = 9.7
    grid_bottom_mm: float = 10.9
    grid_width_mm: float = 260.0   # 52 large boxes: 10 mm cal + 250 mm (10 s) traces
    grid_height_mm: float = 185.0  # 37 large boxes

    # Physical ECG paper calibration
    paper_speed_mm_per_s: float = 25.0
    gain_mm_per_mv: float = 10.0

    # Calibration pulse zone inside grid [0, 10 mm]
    cal_zone_width_mm: float = 10.0
    cal_pulse_start_mm: float = 2.5
    cal_pulse_width_mm: float = 5.0    # 200 ms at 25 mm/s
    cal_pulse_height_mm: float = 10.0  # 1.0 mV at 10 mm/mV

    # Four columns x 2.5 s = 62.5 mm each, starting at x_grid = 10.0 mm
    column_duration_s: float = 2.5
    num_columns: int = 4
    rhythm_duration_s: float = 10.0
    rhythm_lead: str = "II"

    # Baselines (0.0 mV) measured upward from grid bottom (exact multiples of 5 mm)
    row_baselines_mm: tuple[float, float, float, float] = (155.0, 110.0, 65.0, 20.0)
    # Lead label offset above row baseline (mm) and right of column start (mm)
    label_dx_mm: float = 1.6
    label_dy_mm: float = 17.8

    @property
    def px_per_mm(self) -> float:
        return self.dpi / MM_PER_INCH

    @property
    def page_width_in(self) -> float:
        return self.page_width_mm / MM_PER_INCH

    @property
    def page_height_in(self) -> float:
        return self.page_height_mm / MM_PER_INCH

    @property
    def page_width_px(self) -> int:
        return int(round(self.page_width_in * self.dpi))

    @property
    def page_height_px(self) -> int:
        return int(round(self.page_height_in * self.dpi))

    @property
    def column_width_mm(self) -> float:
        return self.column_duration_s * self.paper_speed_mm_per_s

    @property
    def trace_start_x_mm(self) -> float:
        """Start of t = 0.0 s in grid-local coordinates (mm)."""
        return self.cal_zone_width_mm

    def time_to_grid_x_mm(self, time_s: float) -> float:
        return self.trace_start_x_mm + time_s * self.paper_speed_mm_per_s

    def grid_x_mm_to_time_s(self, x_mm: float) -> float:
        return (x_mm - self.trace_start_x_mm) / self.paper_speed_mm_per_s

    def mv_to_grid_y_mm(self, mv: float, row_index: int) -> float:
        return self.row_baselines_mm[row_index] + mv * self.gain_mm_per_mv

    def grid_y_mm_to_mv(self, y_mm: float, row_index: int) -> float:
        return (y_mm - self.row_baselines_mm[row_index]) / self.gain_mm_per_mv

    def grid_mm_to_image_px(self, x_grid_mm: float, y_grid_mm: float) -> tuple[float, float]:
        """Convert grid-local (x_mm, y_mm from bottom-left) to PNG (px_x, px_y from top-left)."""
        page_x_mm = self.grid_left_mm + x_grid_mm
        page_y_mm = self.grid_bottom_mm + y_grid_mm
        px_x = page_x_mm * self.px_per_mm
        px_y = (self.page_height_mm - page_y_mm) * self.px_per_mm
        return px_x, px_y

    def image_px_to_grid_mm(self, px_x: float, px_y: float) -> tuple[float, float]:
        """Convert PNG pixel coordinates (origin top-left) to grid-local (x_mm, y_mm)."""
        page_x_mm = px_x / self.px_per_mm
        page_y_mm = self.page_height_mm - (px_y / self.px_per_mm)
        return page_x_mm - self.grid_left_mm, page_y_mm - self.grid_bottom_mm

    def axes_rect_normalized(self) -> tuple[float, float, float, float]:
        """Matplotlib figure-normalized axes rect [left, bottom, width, height]."""
        return (
            self.grid_left_mm / self.page_width_mm,
            self.grid_bottom_mm / self.page_height_mm,
            self.grid_width_mm / self.page_width_mm,
            self.grid_height_mm / self.page_height_mm,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize complete geometry for manifests and frontend signal-space calipers."""
        data = asdict(self)
        data["px_per_mm"] = self.px_per_mm
        data["page_width_px"] = self.page_width_px
        data["page_height_px"] = self.page_height_px
        data["column_width_mm"] = self.column_width_mm
        data["trace_start_x_mm"] = self.trace_start_x_mm
        data["layout_rows"] = [list(r) for r in STANDARD_LAYOUT_GRID]
        return data


DEFAULT_PAGE_GEOMETRY = EcgPageGeometry()
