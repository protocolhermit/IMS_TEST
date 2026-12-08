"""Mermaid Sequence Diagram Generator from Network Events."""
from typing import List, Dict

def generate_mermaid_flow(events: List[Dict[str, str]]) -> str:
    lines = [
        "```mermaid",
        "sequenceDiagram",
        "    autonumber"
    ]
    
    for ev in events:
        src = ev.get("src", "Unknown")
        dst = ev.get("dst", "Unknown")
        msg = ev.get("msg", "")
        
        # Dashed for responses: any token that is a SIP status code, so both
        # "200 OK" and the CLI's "SIP 200" forms are recognised.
        if any(t.isdigit() and len(t) == 3 and t[0] in "123456" for t in msg.split()):
            arrow = "-->>"
        else:
            arrow = "->>"
            
        lines.append(f"    {src}{arrow}{dst}: {msg}")
        
    lines.append("```")
    return "\n".join(lines)
