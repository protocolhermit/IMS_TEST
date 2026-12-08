"""RTP Audio Quality & MOS Calculator per the ITU-T G.107 E-Model (simplified)."""
from typing import Dict


def calculate_mos_score(
    packet_loss_pct: float,
    jitter_ms: float,
    latency_ms: float = 0.0,
    bpl: float = 25.1,
) -> Dict[str, float]:
    """R-factor and MOS for a G.711 call.

    Jitter is folded into an effective one-way delay (latency + 2*jitter +
    10 ms codec), which drives the G.107 delay impairment Id. Packet loss
    drives Ie-eff = Ie + (95 - Ie) * Ppl / (Ppl + Bpl), with Ie = 0 for G.711
    and Bpl = 25.1 (G.711 with PLC, G.113 Appendix I; 4.3 without PLC).
    ponytail: random loss assumed (BurstR = 1); add burst ratio if a capture shows bursty loss.
    """
    r0 = 93.2
    delay = latency_ms + 2.0 * jitter_ms + 10.0
    id_impairment = 0.024 * delay + (0.11 * (delay - 177.3) if delay > 177.3 else 0.0)
    ie_eff = 95.0 * packet_loss_pct / (packet_loss_pct + bpl) if packet_loss_pct > 0 else 0.0

    r_factor = max(0.0, min(100.0, r0 - id_impairment - ie_eff))
    if r_factor <= 0:
        mos = 1.0
    elif r_factor >= 100:
        mos = 4.5
    else:
        mos = 1.0 + 0.035 * r_factor + r_factor * (r_factor - 60.0) * (100.0 - r_factor) * 7.0e-6
        mos = max(1.0, min(4.5, round(mos, 2)))

    return {
        "r_factor": round(r_factor, 2),
        "mos": mos,
        "packet_loss_pct": packet_loss_pct,
        "jitter_ms": jitter_ms,
    }
