"""Physical electrode-potential projection and Wilson Central Terminal 12-lead derivation.

Coordinate system (standard AHA / cardiac anatomical orthogonal axes):
    +X : Leftward (toward LA, 0 deg in frontal hexaxial plane)
    +Y : Inferior (toward LL, +90 deg in frontal hexaxial plane)
    +Z : Anterior (toward anterior chest / V2)

Limb electrodes lie on the Einthoven equilateral triangle in the frontal (X, Y) plane:
    w_RA = (-1/2, -1/(2*sqrt(3)), 0)
    w_LA = (+1/2, -1/(2*sqrt(3)), 0)
    w_LL = ( 0,   +1/sqrt(3),     0)

This yields exact unit-magnitude bipolar limb lead vectors:
    I   = LA - RA = (1, 0, 0)                      [0 deg]
    II  = LL - RA = (1/2, sqrt(3)/2, 0)            [+60 deg]
    III = LL - LA = (-1/2, sqrt(3)/2, 0)           [+120 deg]

And exact Goldberger augmented limb leads (magnitude sqrt(3)/2):
    aVR = RA - (LA + LL)/2                         [-150 deg / +210 deg]
    aVL = LA - (RA + LL)/2                         [-30 deg]
    aVF = LL - (RA + LA)/2                         [+90 deg]

Precordial electrodes (C1..C6) are projected onto anatomical horizontal-chest 3D lead
vectors with documented chest-wall proximity weighting, referenced strictly against
the Wilson Central Terminal:
    WCT = (RA + LA + LL) / 3
    Vk  = Ck - WCT
"""

from __future__ import annotations

import math

import numpy as np

from cardiotrace import LEAD_ORDER

LIMB_LEAD_NAMES: tuple[str, ...] = ("I", "II", "III", "aVR", "aVL", "aVF")
PRECORDIAL_LEAD_NAMES: tuple[str, ...] = ("V1", "V2", "V3", "V4", "V5", "V6")
ELECTRODE_NAMES: tuple[str, ...] = ("RA", "LA", "LL", "C1", "C2", "C3", "C4", "C5", "C6")

_SQRT3 = math.sqrt(3.0)

# Exact Einthoven equilateral limb electrode projection vectors (mV per unit dipole)
LIMB_ELECTRODE_VECTORS: dict[str, np.ndarray] = {
    "RA": np.array([-0.5, -1.0 / (2.0 * _SQRT3), 0.0], dtype=np.float64),
    "LA": np.array([+0.5, -1.0 / (2.0 * _SQRT3), 0.0], dtype=np.float64),
    "LL": np.array([0.0, +1.0 / _SQRT3, 0.0], dtype=np.float64),
}

# Documented anatomical 3D precordial chest electrode projection vectors
# (+X left, +Y inferior, +Z anterior), scaled by realistic chest proximity sensitivity.
# Direction sweep from right-anterior (V1) through anterior (V2-V3) to left-lateral (V5-V6)
# produces natural R-wave progression (rS -> RS -> qRs -> qR) from a single 3D dipole.
PRECORDIAL_ELECTRODE_VECTORS: dict[str, np.ndarray] = {
    "C1": np.array([-0.42, -0.06, +0.96], dtype=np.float64),
    "C2": np.array([+0.06, -0.04, +1.28], dtype=np.float64),
    "C3": np.array([+0.58, +0.10, +1.06], dtype=np.float64),
    "C4": np.array([+0.96, +0.20, +0.62], dtype=np.float64),
    "C5": np.array([+1.06, +0.18, +0.20], dtype=np.float64),
    "C6": np.array([+1.00, +0.14, -0.10], dtype=np.float64),
}

ELECTRODE_PROJECTION_VECTORS: dict[str, np.ndarray] = {
    **LIMB_ELECTRODE_VECTORS,
    **PRECORDIAL_ELECTRODE_VECTORS,
}


def project_dipole_to_electrodes(
    dipole_mv: np.ndarray,
    common_mode_offset_mv: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Project a (N, 3) cardiac dipole trajectory onto 9 physical body-surface electrodes.

    Parameters
    ----------
    dipole_mv:
        Array of shape (N, 3) containing [Dx(t), Dy(t), Dz(t)] in mV dipole units.
    common_mode_offset_mv:
        Optional (N,) torso common-mode potential offset (cancelled identically by
        bipolar differences and Wilson Central Terminal referencing).
    """
    if dipole_mv.ndim != 2 or dipole_mv.shape[1] != 3:
        raise ValueError(f"dipole_mv must have shape (N, 3), got {dipole_mv.shape}")

    cm = (
        np.zeros(dipole_mv.shape[0], dtype=np.float64)
        if common_mode_offset_mv is None
        else np.asarray(common_mode_offset_mv, dtype=np.float64)
    )
    electrodes: dict[str, np.ndarray] = {}
    for name in ELECTRODE_NAMES:
        vec = ELECTRODE_PROJECTION_VECTORS[name]
        electrodes[name] = np.asarray(dipole_mv @ vec + cm, dtype=np.float64)
    return electrodes


def derive_12_lead_from_electrodes(
    electrodes_mv: dict[str, np.ndarray],
) -> dict[str, np.ndarray]:
    """Derive all 12 standard scalar ECG leads strictly from electrode potentials.

    Limb leads follow exact Einthoven and Goldberger definitions.
    Precordial leads are referenced against the Wilson Central Terminal (WCT).
    """
    ra = np.asarray(electrodes_mv["RA"], dtype=np.float64)
    la = np.asarray(electrodes_mv["LA"], dtype=np.float64)
    ll = np.asarray(electrodes_mv["LL"], dtype=np.float64)

    wct = (ra + la + ll) / 3.0

    leads: dict[str, np.ndarray] = {
        "I": la - ra,
        "II": ll - ra,
        "III": ll - la,
        "aVR": ra - 0.5 * (la + ll),
        "aVL": la - 0.5 * (ra + ll),
        "aVF": ll - 0.5 * (ra + la),
        "V1": np.asarray(electrodes_mv["C1"], dtype=np.float64) - wct,
        "V2": np.asarray(electrodes_mv["C2"], dtype=np.float64) - wct,
        "V3": np.asarray(electrodes_mv["C3"], dtype=np.float64) - wct,
        "V4": np.asarray(electrodes_mv["C4"], dtype=np.float64) - wct,
        "V5": np.asarray(electrodes_mv["C5"], dtype=np.float64) - wct,
        "V6": np.asarray(electrodes_mv["C6"], dtype=np.float64) - wct,
    }
    return {name: leads[name] for name in LEAD_ORDER}


def verify_lead_identities(leads_mv: dict[str, np.ndarray]) -> dict[str, float]:
    """Compute maximum absolute algebraic residuals (mV) for standard limb-lead laws."""
    lead_i = np.asarray(leads_mv["I"], dtype=np.float64)
    lead_ii = np.asarray(leads_mv["II"], dtype=np.float64)
    lead_iii = np.asarray(leads_mv["III"], dtype=np.float64)
    avr = np.asarray(leads_mv["aVR"], dtype=np.float64)
    avl = np.asarray(leads_mv["aVL"], dtype=np.float64)
    avf = np.asarray(leads_mv["aVF"], dtype=np.float64)

    einthoven_res = float(np.max(np.abs(lead_ii - (lead_i + lead_iii))))
    avr_res = float(np.max(np.abs(avr + 0.5 * (lead_i + lead_ii))))
    avl_res = float(np.max(np.abs(avl - 0.5 * (lead_i - lead_iii))))
    avf_res = float(np.max(np.abs(avf - 0.5 * (lead_ii + lead_iii))))
    aug_sum_res = float(np.max(np.abs(avr + avl + avf)))

    return {
        "einthoven_max_residual_mv": einthoven_res,
        "avr_max_residual_mv": avr_res,
        "avl_max_residual_mv": avl_res,
        "avf_max_residual_mv": avf_res,
        "augmented_sum_max_residual_mv": aug_sum_res,
        "augmented_max_residual_mv": max(avr_res, avl_res, avf_res, aug_sum_res),
    }
