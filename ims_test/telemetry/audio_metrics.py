# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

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
    if bpl <= 0:
        raise ValueError(f"bpl must be positive, got {bpl}")
    loss = max(0.0, packet_loss_pct)
    jitter = max(0.0, jitter_ms)
    latency = max(0.0, latency_ms)

    r0 = 93.2
    delay = latency + 2.0 * jitter + 10.0
    id_impairment = 0.024 * delay + (0.11 * (delay - 177.3) if delay > 177.3 else 0.0)
    ie_eff = 95.0 * loss / (loss + bpl) if loss > 0 else 0.0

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
