"use strict";
/**
 * API client connecting the VS Code extension to the NexusAI FastAPI backend.
 */
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.NexusAIClient = void 0;
const vscode = __importStar(require("vscode"));
class NexusAIClient {
    getServerUrl() {
        const config = vscode.workspace.getConfiguration("nexusai");
        return config.get("serverUrl", "http://localhost:8000").replace(/\/$/, "");
    }
    getApiKey() {
        const config = vscode.workspace.getConfiguration("nexusai");
        return config.get("apiKey", "").trim();
    }
    getHeaders() {
        const headers = {
            "Content-Type": "application/json",
        };
        const key = this.getApiKey();
        if (key) {
            headers["Authorization"] = `Bearer ${key}`;
        }
        return headers;
    }
    async streamChat(messages, onToken, onDone, onError) {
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
                if (done)
                    break;
                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                buffer = lines.pop() || "";
                for (const line of lines) {
                    const trimmed = line.trim();
                    if (!trimmed.startsWith("data: "))
                        continue;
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
                    }
                    catch {
                        // Non-JSON line or keep-alive
                    }
                }
            }
            onDone();
        }
        catch (err) {
            onError(err);
        }
    }
    async analyzeCode(code, task, filename, context, workspaceId) {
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
    async reviewCode(code, filename) {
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
    async indexWorkspace(path, name) {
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
    async proposePatch(targetFile, originalCode, instructions, workspaceId) {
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
    async approvePatch(patchId, workspaceRoot) {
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
exports.NexusAIClient = NexusAIClient;
//# sourceMappingURL=apiClient.js.map