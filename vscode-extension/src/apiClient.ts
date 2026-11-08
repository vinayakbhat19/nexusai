/**
 * API client connecting the VS Code extension to the NexusAI FastAPI backend.
 */

import * as vscode from "vscode";

export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

export class NexusAIClient {
  private getServerUrl(): string {
    const config = vscode.workspace.getConfiguration("nexusai");
    return config.get<string>("serverUrl", "http://localhost:8000").replace(/\/$/, "");
  }

  private getApiKey(): string {
    const config = vscode.workspace.getConfiguration("nexusai");
    return config.get<string>("apiKey", "").trim();
  }

  private getHeaders(): Record<string, string> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    const key = this.getApiKey();
    if (key) {
      headers["Authorization"] = `Bearer ${key}`;
    }
    return headers;
  }

  async streamChat(
    messages: ChatMessage[],
    onToken: (token: string) => void,
    onDone: () => void,
    onError: (err: Error) => void
  ): Promise<void> {
    const url = `${this.getServerUrl()}/v1/chat/completions`;
    const payload = {
      model: "foxy-3.8b",
      messages,
      stream: true,
    };

    try {
      const res = await fetch(url, {
        method: "POST",
        headers: this.getHeaders(),
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const text = await res.text();
        throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
      }

      if (!res.body) {
        throw new Error("No response body received from server.");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data: ")) continue;

          const dataStr = trimmed.slice(6).trim();
          if (dataStr === "[DONE]") {
            onDone();
            return;
          }

          try {
            const parsed = JSON.parse(dataStr);
            const delta = parsed.choices?.[0]?.delta?.content;
            if (delta) {
              onToken(delta);
            }
          } catch {
            // Non-JSON line or keep-alive
          }
        }
      }

      onDone();
    } catch (err: any) {
      onError(err);
    }
  }

  async analyzeCode(
    code: string,
    task: string,
    filename?: string,
    context?: string,
    workspaceId?: string
  ): Promise<any> {
    const url = `${this.getServerUrl()}/api/code/analyze`;
    const res = await fetch(url, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({
        code,
        task,
        filename,
        context,
        workspace_id: workspaceId,
      }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Code analysis failed (${res.status}): ${err}`);
    }
    return res.json();
  }

  async reviewCode(code: string, filename?: string): Promise<any> {
    const url = `${this.getServerUrl()}/api/code/review`;
    const res = await fetch(url, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({ code, filename }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Code review failed (${res.status}): ${err}`);
    }
    return res.json();
  }

  async indexWorkspace(path: string, name?: string): Promise<any> {
    const url = `${this.getServerUrl()}/api/code/index`;
    const res = await fetch(url, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({ path, name }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Workspace indexing failed (${res.status}): ${err}`);
    }
    return res.json();
  }

  async proposePatch(
    targetFile: string,
    originalCode: string,
    instructions: string,
    workspaceId?: string
  ): Promise<any> {
    const url = `${this.getServerUrl()}/api/code/patch`;
    const res = await fetch(url, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({
        target_file: targetFile,
        original_code: originalCode,
        instructions,
        workspace_id: workspaceId,
      }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Patch proposal failed (${res.status}): ${err}`);
    }
    return res.json();
  }

  async approvePatch(patchId: string, workspaceRoot?: string): Promise<any> {
    const url = `${this.getServerUrl()}/api/code/patch/${patchId}/approve`;
    const res = await fetch(url, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({ workspace_root: workspaceRoot }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Patch approval failed (${res.status}): ${err}`);
    }
    return res.json();
  }
}
