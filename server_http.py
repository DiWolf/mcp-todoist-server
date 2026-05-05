#!/usr/bin/env python3
"""
MCP Server para Todoist - Modo HTTP/SSE
Permite correr el agente en un servidor remoto (Proxmox, VPS, etc.)
y conectarlo a Kimi vía URL.

Uso:
    TODOIST_API_TOKEN=tu-token python server_http.py

Variables de entorno:
    TODOIST_API_TOKEN - Requerido. Token de API de Todoist.
    MCP_HOST          - Opcional. Host para escuchar (default: 0.0.0.0)
    MCP_PORT          - Opcional. Puerto (default: 3001)
    MCP_API_KEY       - Opcional. API key para proteger el endpoint.
"""
import os
import sys
from typing import Optional

import requests
from fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.routing import Mount, Route
import uvicorn

# ─── Configuración ───
TODOIST_API_TOKEN = os.environ.get("TODOIST_API_TOKEN", "")
MCP_HOST = os.environ.get("MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.environ.get("MCP_PORT", "3001"))
MCP_API_KEY = os.environ.get("MCP_API_KEY", "")

if not TODOIST_API_TOKEN:
    print("ERROR: Define la variable de entorno TODOIST_API_TOKEN", file=sys.stderr)
    sys.exit(1)

HEADERS = {
    "Authorization": f"Bearer {TODOIST_API_TOKEN}",
    "Content-Type": "application/json",
}

# ─── Inicializar MCP ───
mcp = FastMCP("todoist")


# ─── Middleware de autenticación (opcional) ───
def check_auth(request: Request) -> bool:
    if not MCP_API_KEY:
        return True
    auth = request.headers.get("x-api-key", "")
    return auth == MCP_API_KEY


# ─── Herramientas ───
@mcp.tool()
def add_task(content: str, project_id: Optional[str] = None, due_string: Optional[str] = None, priority: Optional[int] = None) -> str:
    """
    Crea una nueva tarea en Todoist.

    Args:
        content: El texto/descripción de la tarea.
        project_id: (Opcional) ID del proyecto donde crear la tarea.
        due_string: (Opcional) Fecha en lenguaje natural, ej: "tomorrow", "next Monday".
        priority: (Opcional) Prioridad de 1 (normal) a 4 (urgente).
    """
    payload = {"content": content}
    if project_id:
        payload["project_id"] = project_id
    if due_string:
        payload["due_string"] = due_string
    if priority:
        payload["priority"] = priority

    resp = requests.post(f"https://api.todoist.com/rest/v2/tasks", headers=HEADERS, json=payload)
    if resp.status_code == 200:
        task = resp.json()
        return f"✅ Tarea creada: '{task['content']}' (ID: {task['id']}, URL: {task.get('url', 'N/A')})"
    else:
        return f"❌ Error al crear tarea: {resp.status_code} - {resp.text}"


@mcp.tool()
def list_projects() -> str:
    """Lista todos los proyectos disponibles en Todoist."""
    resp = requests.get("https://api.todoist.com/rest/v2/projects", headers=HEADERS)
    if resp.status_code != 200:
        return f"❌ Error: {resp.status_code} - {resp.text}"

    projects = resp.json()
    if not projects:
        return "No tienes proyectos."

    lines = ["📁 Proyectos en Todoist:"]
    for p in projects:
        lines.append(f"  • {p['name']} (ID: {p['id']})")
    return "\n".join(lines)


@mcp.tool()
def list_tasks(project_id: Optional[str] = None, filter_string: Optional[str] = None) -> str:
    """
    Lista tareas activas de Todoist.

    Args:
        project_id: (Opcional) Filtrar por proyecto.
        filter_string: (Opcional) Filtro en lenguaje natural, ej: "today", "overdue", "p1".
    """
    params = {}
    if project_id:
        params["project_id"] = project_id
    if filter_string:
        params["filter"] = filter_string

    resp = requests.get("https://api.todoist.com/rest/v2/tasks", headers=HEADERS, params=params)
    if resp.status_code != 200:
        return f"❌ Error: {resp.status_code} - {resp.text}"

    tasks = resp.json()
    if not tasks:
        return "No hay tareas pendientes."

    lines = [f"📝 Tareas ({len(tasks)}):"]
    for t in tasks:
        due = t.get("due", {})
        due_str = f" [📅 {due.get('string', 'sin fecha')}]" if due else ""
        priority = "🔴" if t.get("priority") == 4 else "🟠" if t.get("priority") == 3 else "🟡" if t.get("priority") == 2 else "⚪"
        lines.append(f"  {priority} {t['content']}{due_str} (ID: {t['id']})")
    return "\n".join(lines)


@mcp.tool()
def close_task(task_id: str) -> str:
    """Marca una tarea como completada."""
    resp = requests.post(f"https://api.todoist.com/rest/v2/tasks/{task_id}/close", headers=HEADERS)
    if resp.status_code == 204:
        return f"✅ Tarea {task_id} completada."
    else:
        return f"❌ Error: {resp.status_code} - {resp.text}"


@mcp.tool()
def delete_task(task_id: str) -> str:
    """Elimina una tarea permanentemente."""
    resp = requests.delete(f"https://api.todoist.com/rest/v2/tasks/{task_id}", headers=HEADERS)
    if resp.status_code == 204:
        return f"🗑️ Tarea {task_id} eliminada."
    else:
        return f"❌ Error: {resp.status_code} - {resp.text}"


# ─── Starlette app con SSE ───
sse = SseServerTransport("/messages/")

async def handle_sse(request: Request):
    if not check_auth(request):
        from starlette.responses import JSONResponse
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    async with sse.connect_session(
        request.scope, request.receive, request._send
    ) as [read_stream, write_stream]:
        await mcp._mcp_server.run(
            read_stream,
            write_stream,
            mcp._mcp_server.create_initialization_options(),
        )

async def handle_messages(request: Request):
    if not check_auth(request):
        from starlette.responses import JSONResponse
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    return await sse.handle_post_message(request.scope, request.receive, request._send)

app = Starlette(
    debug=False,
    routes=[
        Route("/sse", endpoint=handle_sse),
        Mount("/messages/", app=handle_messages),
    ],
)

if __name__ == "__main__":
    print(f"🚀 MCP Todoist Server corriendo en http://{MCP_HOST}:{MCP_PORT}")
    print(f"   SSE endpoint: http://{MCP_HOST}:{MCP_PORT}/sse")
    if MCP_API_KEY:
        print(f"   Protegido con API Key")
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)
