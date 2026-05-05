# MCP Server - Todoist

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that lets AI agents manage your Todoist tasks. Works with any MCP-compatible client (Kimi, Claude, etc.).

## Features

- **Add tasks** with natural language due dates and priorities
- **List tasks** with filters (today, overdue, by project)
- **List projects**
- **Close/complete tasks**
- **Delete tasks**
- HTTP/SSE transport — runs anywhere (local, VPS, Proxmox, cloud)

## Quick Start

### 1. Get your Todoist API Token

Go to [Todoist Integrations](https://app.todoist.com/app/settings/integrations/developer) and copy your **API token**.

### 2. Install & Run

```bash
git clone https://github.com/DiWolf/mcp-todoist-server.git
cd mcp-todoist-server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run the server
TODOIST_API_TOKEN="your-token-here" python server_http.py
```

The server will start on `http://0.0.0.0:3001` by default.

### 3. Connect your MCP client

#### Kimi

Add to your MCP servers config:

```json
{
  "mcpServers": {
    "todoist": {
      "url": "http://localhost:3001/sse",
      "headers": {
        "x-api-key": "optional-api-key"
      }
    }
  }
}
```

#### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "todoist": {
      "command": "/path/to/.venv/bin/python",
      "args": ["/path/to/server_http.py"],
      "env": {
        "TODOIST_API_TOKEN": "your-token-here"
      }
    }
  }
}
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TODOIST_API_TOKEN` | Yes | — | Your Todoist API token |
| `MCP_HOST` | No | `0.0.0.0` | Host to bind to |
| `MCP_PORT` | No | `3001` | Port to listen on |
| `MCP_API_KEY` | No | — | Optional API key for SSE endpoint protection |

## Tools

| Tool | Description |
|------|-------------|
| `add_task` | Create a task with content, due date, priority, and project |
| `list_tasks` | List active tasks with optional project/filter |
| `list_projects` | List all your Todoist projects |
| `close_task` | Mark a task as completed |
| `delete_task` | Permanently delete a task |

## Deployment Options

### Proxmox LXC Container

See [PROXMOX_SETUP.md](PROXMOX_SETUP.md) for a complete step-by-step guide.

### Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY server_http.py .
EXPOSE 3001
ENV TODOIST_API_TOKEN=""
ENV MCP_HOST=0.0.0.0
ENV MCP_PORT=3001
CMD ["python", "server_http.py"]
```

### Systemd Service

```ini
[Unit]
Description=MCP Todoist Server
After=network.target

[Service]
Type=simple
User=mcp
WorkingDirectory=/opt/mcp-todoist
EnvironmentFile=/opt/mcp-todoist/.env
ExecStart=/opt/mcp-todoist/.venv/bin/python /opt/mcp-todoist/server_http.py
Restart=always

[Install]
WantedBy=multi-user.target
```

## License

MIT
