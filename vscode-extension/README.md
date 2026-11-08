# NexusAI — Foxy VS Code Extension

Official native VS Code extension for the **NexusAI** developer platform, powered by the unified **Foxy 3.8B** assistant.

---

## Features

- **Foxy 3.8B Chat Sidebar**: Native sidebar chat interface with token-by-token streaming responses.
- **Selected-Code Intelligence**:
  - `NexusAI: Explain Selected Code`: Deep contextual analysis of selected functions, classes, or blocks.
  - `NexusAI: Find Bugs`: Detection of logical flaws, unhandled exceptions, and race conditions.
  - `NexusAI: Generate Tests`: Produces automated test fixtures with edge cases.
- **Workspace Architecture Analysis**:
  - `NexusAI: Analyze Workspace` & `NexusAI: Explain Project Architecture`: Incremental repository indexing, symbol extraction, and module dependency graph explanation.
- **Safe Patch Previews**: Proposes code modifications via native VS Code diff views with explicit user approval required before disk writes.

---

## Configuration

In VS Code Settings (`Cmd+,` or `Ctrl+,`), search for **NexusAI**:

- `nexusai.serverUrl`: FastAPI server URL (Default: `http://localhost:8000`)
- `nexusai.apiKey`: Developer API Key generated from NexusAI (`nx_live_...`)
- `nexusai.model`: Public assistant alias (Default: `foxy-3.8b`)

---

## Development

```bash
cd vscode-extension
npm install
npm run compile
```

