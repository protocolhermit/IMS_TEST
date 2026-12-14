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

"""Mermaid Sequence Diagram Generator from Network Events."""
import re
from typing import Dict, List

_DIAMETER_ANSWERS = frozenset({
    "CEA", "DWA", "DPA",
    "UAA", "SAA", "LIA", "MAA", "RTA", "PPA",
    "UDA", "PUA", "SNA", "PNA",
    "AAA", "STA", "ASA", "RAA",
    "CCA", "ACA",
})
_UNSAFE_PARTICIPANT_RE = re.compile(r"[:;\r\n]+|->")


def _sanitize_participant(name: str) -> str:
    return _UNSAFE_PARTICIPANT_RE.sub("_", str(name)).strip() or "Unknown"


def _is_response_msg(msg: str) -> bool:
    tokens = msg.split()[:2]
    for tok in tokens:
        if tok.isdigit() and len(tok) == 3 and tok[0] in "123456":
            return True
        if tok.upper() in _DIAMETER_ANSWERS:
            return True
    return False


def generate_mermaid_flow(events: List[Dict[str, str]]) -> str:
    lines = [
        "```mermaid",
        "sequenceDiagram",
        "    autonumber",
    ]

    for ev in events:
        src = _sanitize_participant(ev.get("src", "Unknown"))
        dst = _sanitize_participant(ev.get("dst", "Unknown"))
        msg = " ".join(str(ev.get("msg", "")).splitlines()).strip()

        arrow = "-->>" if _is_response_msg(msg) else "->>"
        lines.append(f"    {src}{arrow}{dst}: {msg}")

    lines.append("```")
    return "\n".join(lines)
