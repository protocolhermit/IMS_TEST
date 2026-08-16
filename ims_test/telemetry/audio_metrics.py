"""RTP Audio Quality & MOS Calculator per ITU-T G.107 E-Model."""
from typing import Dict

def calculate_mos_score(packet_loss_pct: float, jitter_ms: float) -> Dict[str, float]:
    # Baseline R0
    r0 = 93.2
    
    # Delay / Jitter impairment Id
    id_impairment = 0.024 * jitter_ms + (0.11 * (jitter_ms - 177.3) if jitter_ms > 177.3 else 0.0)
    
    # Equipment / Packet loss impairment Ie-eff (ITU-T G.107 standard 95.0 factor for G.711 / standard loss)
    ie_eff = 95.0 * (packet_loss_pct / (packet_loss_pct + 10.0)) if packet_loss_pct > 0 else 0.0
    
    r_factor = max(0.0, min(100.0, r0 - id_impairment - ie_eff))
    
    # Convert R to MOS (1.0 to 4.5)
    if r_factor <= 0:
        mos = 1.0
    elif r_factor >= 100:
        mos = 4.5
    else:
        mos = 1.0 + 0.035 * r_factor + (r_factor * (r_factor - 60.0) * (100.0 - r_factor) * 7.0e-6)
        mos = max(1.0, min(4.5, round(mos, 2)))
        
    return {
        "r_factor": round(r_factor, 2),
        "mos": mos,
        "packet_loss_pct": packet_loss_pct,
        "jitter_ms": jitter_ms
    }
