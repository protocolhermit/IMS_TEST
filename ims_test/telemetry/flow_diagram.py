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
        
        # Determine arrow style: dashed for responses, solid for requests
        if any(msg.startswith(code) for code in ["100", "180", "183", "200", "403", "480", "488", "500"]):
            arrow = "-->>"
        else:
            arrow = "->>"
            
        lines.append(f"    {src}{arrow}{dst}: {msg}")
        
    lines.append("```")
    return "\n".join(lines)
