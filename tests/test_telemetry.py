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

import pytest
from pathlib import Path
import asyncio
from unittest.mock import patch, AsyncMock, MagicMock

from ims_test.telemetry.flow_diagram import generate_mermaid_flow
from ims_test.telemetry.audio_metrics import calculate_mos_score
from ims_test.telemetry.capture import PacketCapture


def test_generate_mermaid_sequence_diagram():
    events = [
        {"src": "UE_A", "dst": "P_CSCF", "msg": "SIP INVITE"},
        {"src": "P_CSCF", "dst": "UE_A", "msg": "100 Trying"},
        {"src": "P_CSCF", "dst": "S_CSCF", "msg": "SIP INVITE"},
        {"src": "S_CSCF", "dst": "UE_B", "msg": "SIP INVITE"},
        {"src": "UE_B", "dst": "S_CSCF", "msg": "180 Ringing"},
        {"src": "UE_B", "dst": "S_CSCF", "msg": "200 OK"},
    ]
    mermaid_md = generate_mermaid_flow(events)
    assert "sequenceDiagram" in mermaid_md
    assert "autonumber" in mermaid_md
    assert "UE_A->>P_CSCF: SIP INVITE" in mermaid_md
    assert "UE_B-->>S_CSCF: 200 OK" in mermaid_md


def test_generate_mermaid_sequence_diagram_defaults_and_responses():
    events = [
        {"msg": "403 Forbidden"},
        {"src": "UE_A", "dst": "P_CSCF", "msg": "480 Temporarily Unavailable"},
        {"src": "UE_A", "dst": "P_CSCF", "msg": "488 Not Acceptable Here"},
        {"src": "UE_A", "dst": "P_CSCF", "msg": "500 Server Internal Error"},
        {"src": "UE_A", "dst": "P_CSCF", "msg": "183 Session Progress"},
        {"src": "UE_A", "dst": "P_CSCF", "msg": "ACK"},
    ]
    mermaid_md = generate_mermaid_flow(events)
    assert "Unknown-->>Unknown: 403 Forbidden" in mermaid_md
    assert "UE_A-->>P_CSCF: 480 Temporarily Unavailable" in mermaid_md
    assert "UE_A-->>P_CSCF: 488 Not Acceptable Here" in mermaid_md
    assert "UE_A-->>P_CSCF: 500 Server Internal Error" in mermaid_md
    assert "UE_A-->>P_CSCF: 183 Session Progress" in mermaid_md
    assert "UE_A->>P_CSCF: ACK" in mermaid_md


def test_rtp_mos_calculation_perfect_conditions():
    metrics = calculate_mos_score(packet_loss_pct=0.0, jitter_ms=2.0)
    assert metrics["mos"] >= 4.3
    assert metrics["r_factor"] >= 90.0


def test_rtp_mos_calculation_degraded_conditions():
    metrics = calculate_mos_score(packet_loss_pct=15.0, jitter_ms=80.0)
    assert metrics["mos"] < 3.0
    assert metrics["r_factor"] < 60.0


def test_rtp_mos_calculation_extreme_conditions():
    # Extremely high loss and jitter
    metrics = calculate_mos_score(packet_loss_pct=100.0, jitter_ms=500.0)
    assert metrics["mos"] == 1.0
    assert metrics["r_factor"] == 0.0

    # Test boundary / clamping behavior
    metrics_zero = calculate_mos_score(packet_loss_pct=0.0, jitter_ms=0.0)
    assert 1.0 <= metrics_zero["mos"] <= 4.5
    assert metrics_zero["packet_loss_pct"] == 0.0
    assert metrics_zero["jitter_ms"] == 0.0


@pytest.mark.asyncio
async def test_packet_capture_start_stop(tmp_path: Path):
    pcap_path = tmp_path / "test.pcap"
    capture = PacketCapture(output_pcap=pcap_path, interface="lo", filter_expr="udp port 5060")

    mock_proc = MagicMock()
    mock_proc.returncode = None
    mock_proc.terminate = MagicMock()
    mock_proc.kill = MagicMock()
    mock_proc.wait = AsyncMock(return_value=0)

    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=mock_proc)) as mock_exec:
        await capture.start()
        mock_exec.assert_called_once_with(
            "dumpcap", "-i", "lo", "-w", str(pcap_path), "-q", "-f", "udp port 5060",
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
        )
        assert capture.proc == mock_proc

        await capture.stop()
        mock_proc.terminate.assert_called_once()
        mock_proc.wait.assert_called_once()


@pytest.mark.asyncio
async def test_packet_capture_not_found(tmp_path: Path):
    pcap_path = tmp_path / "test.pcap"
    capture = PacketCapture(output_pcap=pcap_path)

    with patch("asyncio.create_subprocess_exec", AsyncMock(side_effect=FileNotFoundError)):
        await capture.start()
        assert capture.proc is None
        # stop shouldn't raise error
        await capture.stop()


@pytest.mark.asyncio
async def test_packet_capture_stop_timeout_kill(tmp_path: Path):
    pcap_path = tmp_path / "test.pcap"
    capture = PacketCapture(output_pcap=pcap_path)

    mock_proc = MagicMock()
    mock_proc.returncode = None
    mock_proc.terminate = MagicMock()
    mock_proc.kill = MagicMock()
    mock_proc.wait = AsyncMock(side_effect=asyncio.TimeoutError)

    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=mock_proc)):
        await capture.start()
        await capture.stop()
        mock_proc.terminate.assert_called_once()
        mock_proc.kill.assert_called_once()


def test_mermaid_marks_cli_style_responses_dashed():
    from ims_test.telemetry.flow_diagram import generate_mermaid_flow
    out = generate_mermaid_flow([
        {"src": "A", "dst": "B", "msg": "SIP INVITE"},
        {"src": "B", "dst": "A", "msg": "SIP 200"},
        {"src": "B", "dst": "A", "msg": "DIAMETER CCR"},
    ])
    assert "A->>B: SIP INVITE" in out and "B-->>A: SIP 200" in out and "B->>A: DIAMETER CCR" in out


@pytest.mark.asyncio
async def test_packet_capture_stop_reaps_killed_proc_and_ignores_process_lookup(tmp_path: Path):
    capture = PacketCapture(output_pcap=tmp_path / "c.pcap")
    proc = MagicMock()
    proc.returncode = None
    proc.terminate = MagicMock()
    proc.kill = MagicMock()
    proc.wait = AsyncMock(side_effect=[asyncio.TimeoutError, -9])
    capture.proc = proc

    await capture.stop()
    proc.kill.assert_called_once()
    assert proc.wait.await_count == 2

    proc2 = MagicMock()
    proc2.returncode = None
    proc2.terminate = MagicMock(side_effect=ProcessLookupError)
    capture.proc = proc2
    await capture.stop()


def test_mermaid_marks_diameter_answers_dashed_and_sanitizes_syntax():
    out = generate_mermaid_flow([
        {"src": "SUT", "dst": "HSS", "msg": "DIAMETER UDR"},
        {"src": "HSS", "dst": "SUT", "msg": "DIAMETER UDA"},
        {"src": "HSS", "dst": "SUT", "msg": "DIAMETER CCA"},
        {"src": "UE:A", "dst": "SUT;1", "msg": "SIP INVITE 200\nSDP"},
    ])
    assert "SUT->>HSS: DIAMETER UDR" in out
    assert "HSS-->>SUT: DIAMETER UDA" in out
    assert "HSS-->>SUT: DIAMETER CCA" in out
    # "SIP INVITE 200" is a request, not a 200 response; ":" / ";" / "\n" sanitized
    assert "UE_A->>SUT_1: SIP INVITE 200 SDP" in out


def test_mos_score_rejects_non_positive_bpl_and_clamps_negative_inputs():
    with pytest.raises(ValueError, match="bpl"):
        calculate_mos_score(packet_loss_pct=5.0, jitter_ms=10.0, bpl=0.0)
    baseline = calculate_mos_score(packet_loss_pct=0.0, jitter_ms=0.0, latency_ms=0.0)
    neg = calculate_mos_score(packet_loss_pct=-5.0, jitter_ms=-20.0, latency_ms=-50.0)
    assert neg["r_factor"] == baseline["r_factor"]
    assert neg["mos"] == baseline["mos"]
