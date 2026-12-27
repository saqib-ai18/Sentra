# Sentra - MCP Security Gateway

**A security gateway for the Model Context Protocol (MCP) that inspects tool requests and responses, detects sensitive information, and prevents accidental data exposure between AI agents and MCP servers.**

Sentra is a Python-based MCP security gateway that operates between an AI agent and an upstream MCP server. It intercepts tool calls, evaluates their arguments against security policies, inspects returned data, and maintains session-level memory of previously detected secrets.

The goal is to introduce a security enforcement layer into agentic AI workflows without requiring changes to the upstream MCP server.

---

## Table of Contents

- Overview
- Architecture
- Request and Response Flow
- Security Enforcement Flow
- Key Features
- Technology Stack
- Project Structure
- Getting Started
- Docker Deployment
- Live Deployment
- Testing
- Production Verification
- Security Design Considerations
- Current Limitations
- Future Improvements
- Author

---

## Overview

As AI agents increasingly interact with external tools and services through MCP, sensitive information can unintentionally enter tool requests or appear in tool responses.

Sentra addresses this problem by acting as an intermediary between MCP clients and upstream MCP servers.

It provides:

- Inspection of tool arguments before execution.
- Detection of sensitive information.
- Blocking of unsafe requests and responses.
- Session-level secret memory.
- SQLite-based security audit logging.
- Message size restrictions.

Sentra uses the official MCP Python SDK for protocol communication and implements its own security inspection and enforcement logic.

---

## Architecture

Sentra follows a proxy-based architecture.

An MCP client communicates with Sentra instead of connecting directly to the upstream MCP server. Sentra handles tool discovery, request inspection, forwarding, response inspection, and security enforcement.

```mermaid
flowchart TD
    A["AI Agent / MCP Client"] --> B["Sentra Security Gateway"]

    subgraph SENTRA["Sentra Gateway"]
        B --> C["Request Inspection"]
        C --> D["Sensitive Data Detection"]
        D --> E["Security Policy Enforcement"]
        E --> F["Session Memory"]
        F --> G["Forward Approved Request"]

        H["Response Inspection"] --> I["Sensitive Data Detection"]
        I --> J["Response Policy Enforcement"]
        J --> K["Return Approved Response"]

        L["SQLite Audit Logger"]
    end

    G --> M["Upstream MCP Server"]
    M --> H
    E --> L
    J --> L
    K --> A
```

### Main Components

| Component | Responsibility |
|---|---|
| MCP Proxy | Connects the MCP client to the upstream MCP server. |
| Detector | Identifies supported sensitive data patterns. |
| Policy Engine | Applies allow, block, and redact policies. |
| Session Memory | Remembers detected secrets within an individual connection. |
| Audit Logger | Stores security event metadata in SQLite. |
| MCP SDK | Handles MCP protocol communication and transport. |

---

## Request and Response Flow

Sentra inspects both directions of communication.

### 1. Incoming Request Flow

```mermaid
sequenceDiagram
    participant Agent as AI Agent
    participant Sentra as Sentra Gateway
    participant Memory as Session Memory
    participant Detector as Detector
    participant Upstream as Upstream MCP Server

    Agent->>Sentra: Call tool with arguments
    Sentra->>Memory: Check for previously detected secrets
    Memory-->>Sentra: Memory check result

    Sentra->>Detector: Inspect serialized arguments
    Detector-->>Sentra: Detection result

    alt Sensitive information detected
        Sentra-->>Agent: Block tool request
    else Request is safe
        Sentra->>Upstream: Forward tool request
        Upstream-->>Sentra: Tool execution result
    end
```

### 2. Outgoing Response Flow

```mermaid
sequenceDiagram
    participant Upstream as Upstream MCP Server
    participant Sentra as Sentra Gateway
    participant Detector as Detector
    participant Memory as Session Memory
    participant Audit as SQLite Audit Logger
    participant Agent as AI Agent

    Upstream->>Sentra: Return tool result
    Sentra->>Sentra: Serialize complete result
    Sentra->>Detector: Inspect result
    Detector-->>Sentra: Detection result

    alt Sensitive information detected
        Sentra->>Audit: Record security event
        Sentra->>Memory: Remember detected secrets
        Sentra-->>Agent: Block sensitive result
    else Result is safe
        Sentra-->>Agent: Return original result
    end
```

---

## Security Enforcement Flow

Sentra uses a block-based enforcement approach in its current gateway implementation.

```mermaid
flowchart TD
    A["Receive Tool Request"] --> B["Check Message Size"]
    B --> C["Check Session Memory"]
    C --> D["Detect Sensitive Information"]

    D --> E{"Sensitive Data Found?"}

    E -->|Yes| F["Block Request"]
    E -->|No| G["Forward to Upstream"]

    G --> H["Receive Tool Result"]
    H --> I["Check Result Size"]
    I --> J["Inspect Tool Result"]

    J --> K{"Sensitive Data Found?"}

    K -->|Yes| L["Record Audit Event"]
    L --> M["Remember Detected Secrets"]
    M --> N["Block Response"]

    K -->|No| O["Return Original Result"]

    F --> P["Security Event"]
    N --> P
```

### Supported Detection Patterns

The detector currently supports regular-expression-based detection of:

| Category | Detection |
|---|---|
| API-key-like strings | Strings beginning with `sk-` followed by at least eight supported characters. |
| Email addresses | Email address patterns. |
| Indian mobile numbers | Ten-digit mobile numbers with valid starting digits, optionally including the +91 country code. |

Detection is pattern-based and is not guaranteed to identify every possible secret format.

---

## Key Features

### 1. MCP Security Proxy

- Acts as an intermediary between an MCP client and an upstream MCP server.
- Uses Streamable HTTP transport.
- Delegates tool discovery to the upstream server.
- Inspects tool calls before forwarding them.

### 2. Sensitive Data Detection

- Detects supported API-key-like strings.
- Identifies email addresses.
- Identifies Indian mobile numbers.
- Inspects serialized tool arguments and complete serialized tool results.

### 3. Session-Level Secret Memory

Sentra maintains an in-memory collection of previously detected secrets for each MCP connection.

This helps prevent previously detected sensitive values from being reused in subsequent tool requests within the same connection.

Default limits:

| Setting | Default |
|---|---:|
| Maximum secrets | 1,000 |
| Maximum stored secret data | 1 MB |
| Memory TTL | 1 hour |

Memory is maintained in the running process and is not persistent across restarts.

### 4. SQLite Audit Logging

Sentra records security-related events in SQLite.

The audit table stores:

- Event ID
- UTC timestamp
- Event type
- Tool name
- Outcome
- Detected category

**Privacy consideration:** Raw secrets, complete tool arguments, tool results, and session IDs are not stored in audit records.

Audit logging failures do not interrupt security enforcement.

### 5. Message Size Protection

Sentra enforces a maximum serialized message size of 1 MB to limit oversized requests and responses.

### 6. Policy Engine

The policy module supports three actions:

| Policy | Behavior |
|---|---|
| Allow | Allows the original message. |
| Block | Rejects messages containing detected sensitive information. |
| Redact | Replaces detected sensitive values with `[REDACTED]`. |

The current MCP gateway uses blocking enforcement. Redaction is available in the policy module but is not currently exposed as a configurable gateway mode.

### 7. Docker Support

- Containerized application.
- Runs using a non-root application user.
- SQLite database stored under `/data`.
- Database volume support.
- Lightweight single-container deployment.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.15 | Core application |
| MCP Python SDK | MCP client and server communication |
| Uvicorn | ASGI application server |
| SQLite | Security audit persistence |
| Pytest | Automated testing |
| Docker | Containerization |

---

## Project Structure

```text
Sentra/
|
|-- agentguard/
|   |-- __init__.py
|   |-- detector.py
|   |-- guard.py
|   |-- memory.py
|   |-- policy.py
|   |-- proxy.py
|   |-- sessions.py
|   |-- audit.py
|
|-- tests/
|   |-- test_detector.py
|   |-- test_guard.py
|   |-- test_mcp_smoke.py
|   |-- test_memory.py
|   |-- test_policy.py
|   |-- test_proxy.py
|   |-- test_sessions.py
|   |-- test_audit.py
|   |-- test_proxy_audit.py
|   |-- test_proxy_http.py
|
|-- Dockerfile
|-- .dockerignore
|-- .gitignore
|-- requirements.txt
|-- requirements-dev.txt
|-- README.md
```

---

## Getting Started

### Prerequisites

- Python 3.15 or a compatible Python version.
- Git.
- An upstream MCP server using Streamable HTTP.
- An accessible upstream MCP server URL.

### 1. Clone the Repository

```bash
git clone https://github.com/saqib-ai18/Sentra.git
cd Sentra
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure the Upstream MCP Server

Set the upstream MCP server URL.

Windows PowerShell:

```powershell
$env:UPSTREAM_MCP_URL = "http://localhost:8001/mcp"
```

Optionally configure the SQLite database path:

```powershell
$env:SENTRA_DB_PATH = "sentra.db"
```

The upstream MCP server must already be running and accessible.

### 5. Start Sentra

```powershell
python -m uvicorn agentguard.proxy:create_app --factory --host 127.0.0.1 --port 8000
```

Sentra will expose its MCP endpoint at:

```text
http://localhost:8000/mcp
```

Configure your MCP client to connect to this endpoint.

---

## Docker Deployment

### 1. Build the Image

```bash
docker build -t sentra:latest .
```

### 2. Run the Container

For an upstream MCP server running on the host machine at port 8001:

```powershell
docker run -d --name sentra -p 8000:8000 -e UPSTREAM_MCP_URL=http://host.docker.internal:8001/mcp -v sentra-data:/data sentra:latest
```

### 3. Check Container Logs

```powershell
docker logs sentra
```

### 4. Stop the Container

```powershell
docker stop sentra
```

The named Docker volume `sentra-data` stores the SQLite audit database independently of the container lifecycle.

---

## Live Deployment

Sentra is deployed on Render and exposes an MCP endpoint over Streamable HTTP.

**Live MCP Endpoint:**

https://sentra-kr6u.onrender.com/mcp

**Deployment Configuration:**

| Component | Configuration |
|---|---|
| Hosting | Render |
| Deployment | Docker |
| Transport | Streamable HTTP |
| Upstream MCP Server | AgentSandboxes |
| Upstream URL | https://agentsandboxes.fyi/mcp |

### Connecting an MCP Client

Configure your MCP-compatible client with the following server details:

```json
{
  "mcpServers": {
    "sentra": {
      "url": "https://sentra-kr6u.onrender.com/mcp"
    }
  }
}
```

### Free-Tier Considerations

- The service may sleep after inactivity.
- The first request after sleeping may take approximately a minute to complete.
- SQLite data may be lost when the service restarts or redeploys because persistent disk storage is not configured.
- Availability and response times depend on the hosting provider and upstream MCP server.

---

## Testing

Sentra includes automated tests covering detection, policy enforcement, session memory, proxy behavior, HTTP integration, and audit logging.

### Install Development Dependencies

```bash
python -m pip install -r requirements-dev.txt
```

### Run the Test Suite

```bash
python -m pytest -v
```

### Verification

**Last verified result: 95 tests passed.**

The test suite includes coverage for:

- Sensitive data detection.
- Security policy enforcement.
- Session memory behavior.
- Secret reuse prevention.
- MCP proxy request and response handling.
- HTTP gateway behavior.
- Session isolation.
- SQLite audit logging.
- Oversized message handling.

---

## Production Verification

Sentra was deployed and tested using the MCP Inspector.

The following checks were successfully completed:

| Test | Result |
|---|---|
| Render deployment and startup | Passed |
| MCP connection and initialization | Passed |
| Upstream MCP tool discovery | Passed |
| Successful upstream tool invocation | Passed |
| Sensitive email detection in tool arguments | Passed — request blocked |
| Docker container integration | Passed |
| Automated test suite | 95 passed |

**Security verification:** A test email address was submitted through a `search_listings` tool request. Sentra detected the sensitive information and blocked the request before forwarding it.

Response-side sensitive-data blocking is covered by automated tests but has not been independently demonstrated against the deployed public upstream server.

---

## Security Design Considerations

Sentra follows several security-oriented design principles:

- Inspect requests before forwarding them to upstream tools.
- Inspect responses before returning them to the MCP client.
- Maintain session isolation for remembered secrets.
- Avoid storing raw sensitive information in audit records.
- Apply message size restrictions.
- Run the Docker container as a non-root user.
- Keep audit logging separate from security enforcement.

---

## Current Limitations

Sentra is a security-focused MCP gateway prototype. It is not a complete enterprise data-loss prevention platform.

Current limitations include:

1. **Pattern-based detection:** Regular expressions do not cover every possible secret format.
2. **No built-in authentication:** Client authentication and authorization are not implemented.
3. **In-memory session state:** Remembered secrets are lost when the application restarts.
4. **Blocking enforcement:** The live gateway currently blocks sensitive content rather than offering configurable redaction.
5. **SQLite persistence:** Durable audit history requires persistent storage.
6. **Transport scope:** The implementation uses Streamable HTTP; modern sessionless MCP operation has not been verified.

---

## Future Improvements

Potential future enhancements include:

- Configurable security policies.
- Additional sensitive data detection patterns.
- Authentication and authorization.
- More comprehensive security event reporting.
- Configurable audit retention.
- Expanded MCP transport compatibility.

These are potential improvements, not features currently claimed as implemented.

---

## Author

**Mohammed Saqib**

- GitHub: https://github.com/saqib-ai18
- Project: https://github.com/saqib-ai18/Sentra

---

**Sentra - Adding a security layer between AI agents and the tools they use.**