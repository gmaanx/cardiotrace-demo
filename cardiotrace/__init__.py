"""CardioTrace ECG Simulation Studio — Scientific Python Core."""

__version__ = "0.1.0"

LEAD_ORDER: tuple[str, ...] = (
    "I",
    "II",
    "III",
    "aVR",
    "aVL",
    "aVF",
    "V1",
    "V2",
    "V3",
    "V4",
    "V5",
    "V6",
)

STANDARD_LAYOUT_GRID: tuple[tuple[str, str, str, str], ...] = (
    ("I", "aVR", "V1", "V4"),
    ("II", "aVL", "V2", "V5"),
    ("III", "aVF", "V3", "V6"),
)

__all__ = ["__version__", "LEAD_ORDER", "STANDARD_LAYOUT_GRID"]
