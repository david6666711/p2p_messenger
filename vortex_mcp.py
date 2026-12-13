"""MCP stdio server for the official private Secure MCP Tunnel."""
import json
from urllib import request as ur
from pathlib import Path
import os
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

HOME=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".config")/"VortexStudio"
mcp=FastMCP("VORTEX Studio")

def invoke(action,**fields):
    try:
        state=json.loads((HOME/"mcp-session.json").read_text(encoding="utf-8"))
        port=int(state["port"])
        if not 1<=port<=65535:raise ValueError()
        req=ur.Request(f"http://127.0.0.1:{port}/request",data=json.dumps({"action":action,**fields},ensure_ascii=False).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+state["token"]})
        # Local requests must not go through a proxy or follow redirects.
        class NoRedirect(ur.HTTPRedirectHandler):
            def redirect_request(self,*a,**kw):return None
        with ur.build_opener(ur.ProxyHandler({}),NoRedirect()).open(req,timeout=50) as r:
            return json.loads(r.read(1024*1024))
    except Exception:
        return {"error":"Open VORTEX Studio and enable MCP. Local bridge unavailable or request expired."}

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=False))
def studio_status()->dict:
    """Check whether the private VORTEX Studio bridge is enabled."""
    return invoke("status")

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=False))
def list_media()->dict:
    """Request names, durations and numbered IDs of imported media. Local approval required."""
    return invoke("catalog")

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=False))
def project_summary()->dict:
    """Read current timeline metadata and captions after local approval. No files or tokens."""
    return invoke("project")

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False))
def propose_edit(revision:str,target_seconds:float,plan_json:str)->dict:
    """Propose a timeline using list_media IDs and revision. JSON: clips [{source,start,end,speed,text}], narration. Local review and Apply are required."""
    try:plan=json.loads(plan_json)
    except ValueError:return {"error":"Invalid plan JSON"}
    return invoke("propose_edit",revision=revision,target=target_seconds,plan=plan)

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False))
def request_export()->dict:
    """Ask the local user to open the export dialog; cannot choose paths or export unattended."""
    return invoke("export")

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False))
def open_ai_studio()->dict:
    """Ask the local user to open AI Studio for media research and production."""
    return invoke("ai_studio")

if __name__=="__main__":
    mcp.run(transport="stdio")
