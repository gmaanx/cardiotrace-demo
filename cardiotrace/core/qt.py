"""QT / QTc correction utilities and cardiac cycle timing feasibility checks."""

from __future__ import annotations

import math
from typing import Literal

QTCorrectionMethod = Literal["bazett", "fridericia"]


def compute_qtc_bazett_ms(qt_ms: float, rr_s: float) -> float:
    """Compute Bazett QTc (ms) from QT (ms) and RR (seconds): QTc = QT / sqrt(RR)."""
    if rr_s <= 0.0:
        raise ValueError(f"RR interval must be positive, got {rr_s}")
    if qt_ms <= 0.0:
        raise ValueError(f"QT interval must be positive, got {qt_ms}")
    return qt_ms / math.sqrt(rr_s)


def compute_qtc_fridericia_ms(qt_ms: float, rr_s: float) -> float:
    """Compute Fridericia QTc (ms) from QT (ms) and RR (seconds): QTc = QT / RR^(1/3)."""
    if rr_s <= 0.0:
        raise ValueError(f"RR interval must be positive, got {rr_s}")
    if qt_ms <= 0.0:
        raise ValueError(f"QT interval must be positive, got {qt_ms}")
    return qt_ms / (rr_s ** (1.0 / 3.0))


def compute_qtc_ms(qt_ms: float, rr_s: float, method: QTCorrectionMethod) -> float:
    """Compute QTc (ms) using the explicitly named correction method."""
    if method == "bazett":
        return compute_qtc_bazett_ms(qt_ms, rr_s)
    if method == "fridericia":
        return compute_qtc_fridericia_ms(qt_ms, rr_s)
    raise ValueError(f"Unsupported QT correction method: {method!r}")


def compute_qt_from_qtc_ms(qtc_ms: float, rr_s: float, method: QTCorrectionMethod) -> float:
    """Invert QTc (ms) to physical QT interval (ms) for a given RR (seconds)."""
    if rr_s <= 0.0:
        raise ValueError(f"RR interval must be positive, got {rr_s}")
    if qtc_ms <= 0.0:
        raise ValueError(f"QTc interval must be positive, got {qtc_ms}")
    if method == "bazett":
        return qtc_ms * math.sqrt(rr_s)
    if method == "fridericia":
        return qtc_ms * (rr_s ** (1.0 / 3.0))
    raise ValueError(f"Unsupported QT correction method: {method!r}")


def check_cycle_feasibility(
    heart_rate_bpm: float,
    pr_interval_ms: float,
    p_duration_ms: float,
    qrs_duration_ms: float,
    qt_ms: float,
    min_pr_segment_ms: float = 10.0,
    min_jt_interval_ms: float = 95.0,
    min_tp_segment_ms: float = 12.0,
) -> dict[str, float]:
    """Validate that P, QRS, ST, and T fit inside a single RR cycle without overlap.

    Returns computed cycle timing budget in milliseconds. Raises ValueError if
    unintended wave overlap would occur.
    """
    rr_ms = 60_000.0 / heart_rate_bpm
    pr_segment_ms = pr_interval_ms - p_duration_ms
    if pr_segment_ms < min_pr_segment_ms:
        raise ValueError(
            f"PR interval ({pr_interval_ms:.1f} ms) is too short for P-wave duration "
            f"({p_duration_ms:.1f} ms); requires at least {min_pr_segment_ms:.1f} ms "
            f"isoelectric PR segment to avoid P-QRS overlap."
        )

    jt_ms = qt_ms - qrs_duration_ms
    if jt_ms < min_jt_interval_ms:
        raise ValueError(
            f"Physical QT interval ({qt_ms:.1f} ms) is too short for QRS duration "
            f"({qrs_duration_ms:.1f} ms); JT interval ({jt_ms:.1f} ms) must be at least "
            f"{min_jt_interval_ms:.1f} ms so ST-T does not collide with QRS."
        )

    active_cycle_ms = pr_interval_ms + qt_ms
    tp_segment_ms = rr_ms - active_cycle_ms
    if tp_segment_ms < min_tp_segment_ms:
        raise ValueError(
            f"Cardiac cycle overlap detected at {heart_rate_bpm:.1f} bpm (RR={rr_ms:.1f} ms): "
            f"PR ({pr_interval_ms:.1f} ms) + QT ({qt_ms:.1f} ms) = {active_cycle_ms:.1f} ms "
            f"leaves only {tp_segment_ms:.1f} ms TP segment (minimum {min_tp_segment_ms:.1f} ms). "
            f"Reduce heart rate, PR interval, or QTc."
        )

    return {
        "rr_ms": rr_ms,
        "p_duration_ms": p_duration_ms,
        "pr_segment_ms": pr_segment_ms,
        "qrs_duration_ms": qrs_duration_ms,
        "jt_ms": jt_ms,
        "qt_ms": qt_ms,
        "active_cycle_ms": active_cycle_ms,
        "tp_segment_ms": tp_segment_ms,
    }
