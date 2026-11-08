"use strict";
/**
 * Webview View Provider for the Foxy 3.8B chat sidebar in VS Code.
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
exports.FoxyChatViewProvider = void 0;
const vscode = __importStar(require("vscode"));
const apiClient_1 = require("./apiClient");
class FoxyChatViewProvider {
    _extensionUri;
    static viewType = "nexusai.foxyChatView";
    _view;
    _messages = [];
    _client;
    constructor(_extensionUri) {
        this._extensionUri = _extensionUri;
        this._client = new apiClient_1.NexusAIClient();
    }
    resolveWebviewView(webviewView, context, _token) {
        this._view = webviewView;
        webviewView.webview.options = {
            enableScripts: true,
            localResourceRoots: [this._extensionUri],
        };
        webviewView.webview.html = this._getHtmlForWebview(webviewView.webview);
        webviewView.webview.onDidReceiveMessage(async (data) => {
            switch (data.type) {
                case "sendMessage": {
                    await this.handleUserMessage(data.text);
                    break;
                }
                case "quickAction": {
                    await vscode.commands.executeCommand(data.command);
                    break;
                }
            }
        });
    }
    async handleUserMessage(text) {
        if (!text.trim())
            return;
        this._messages.push({ role: "user", content: text });
        this._view?.webview.postMessage({ type: "addUserMessage", text });
        this._view?.webview.postMessage({ type: "startAssistantMessage" });
        let accumulated = "";
        await this._client.streamChat(this._messages, (token) => {
            accumulated += token;
            this._view?.webview.postMessage({ type: "appendToken", token });
        }, () => {
            this._messages.push({ role: "assistant", content: accumulated });
            this._view?.webview.postMessage({ type: "endAssistantMessage" });
        }, (err) => {
            this._view?.webview.postMessage({
                type: "showError",
                error: err.message,
            });
        });
    }
    sendPromptToChat(prompt) {
        this.handleUserMessage(prompt);
    }
    _getHtmlForWebview(webview) {
        return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Foxy 3.8B Chat</title>
  <style>
    :root {
      --bg: var(--vscode-editor-background);
      --fg: var(--vscode-editor-foreground);
      --border: var(--vscode-panel-border, rgba(255, 255, 255, 0.1));
      --accent: #f97316;
      --card-bg: var(--vscode-editorWidget-background, #1e1e1e);
      --input-bg: var(--vscode-input-background, #252526);
    }
    body {
      background: var(--bg);
      color: var(--fg);
      font-family: var(--vscode-font-family);
      font-size: var(--vscode-font-size);
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    header {
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justifyContent: space-between;
      background: rgba(0, 0, 0, 0.2);
    }
    .badge {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      font-weight: 600;
      color: #fed7aa;
      background: rgba(249, 115, 22, 0.12);
      border: 1px solid rgba(249, 115, 22, 0.3);
      padding: 3px 8px;
      border-radius: 12px;
    }
    .status-dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: #10b981;
    }
    #chat-container {
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .msg {
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .msg-header {
      font-size: 11px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .msg-user .msg-header { color: #93c5fd; }
    .msg-ai .msg-header { color: #fed7aa; }
    .msg-bubble {
      padding: 10px 12px;
      border-radius: 8px;
      line-height: 1.5;
      font-size: 13px;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .msg-user .msg-bubble {
      background: var(--vscode-button-secondaryBackground, #2d3748);
      color: #fff;
    }
    .msg-ai .msg-bubble {
      background: var(--card-bg);
      border: 1px solid var(--border);
    }
    #composer {
      padding: 10px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
      background: var(--bg);
    }
    textarea {
      width: 100%;
      box-sizing: border-box;
      background: var(--input-bg);
      color: var(--fg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      font-family: inherit;
      font-size: 13px;
      resize: none;
      outline: none;
    }
    textarea:focus {
      border-color: var(--accent);
    }
    .actions-bar {
      display: flex;
      gap: 6px;
      overflow-x: auto;
    }
    .action-btn {
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid var(--border);
      color: var(--fg);
      padding: 3px 8px;
      border-radius: 4px;
      font-size: 11px;
      cursor: pointer;
      white-space: nowrap;
    }
    .action-btn:hover {
      background: rgba(255, 255, 255, 0.12);
    }
    .send-btn {
      align-self: flex-end;
      background: #ea580c;
      color: #fff;
      border: none;
      padding: 6px 14px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
  </style>
</head>
<body>
  <header>
    <div style="font-weight: 700; font-size: 13px;">NexusAI</div>
    <div class="badge">
      <span class="status-dot"></span>
      <span>🦊 Foxy 3.8B</span>
    </div>
  </header>

  <div id="chat-container">
    <div style="text-align: center; color: #64748b; font-size: 12px; margin: auto 0;">
      Ask Foxy 3.8B anything, or use commands from the editor.
    </div>
  </div>

  <div id="composer">
    <div class="actions-bar">
      <button class="action-btn" onclick="triggerAction('nexusai.explainCode')">Explain Code</button>
      <button class="action-btn" onclick="triggerAction('nexusai.findBugs')">Find Bugs</button>
      <button class="action-btn" onclick="triggerAction('nexusai.generateTests')">Generate Tests</button>
      <button class="action-btn" onclick="triggerAction('nexusai.analyzeWorkspace')">Architecture</button>
    </div>
    <textarea id="prompt-input" rows="2" placeholder="Message Foxy 3.8B... (Enter to send, Shift+Enter for newline)"></textarea>
    <button class="send-btn" onclick="send()">Send</button>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    const chatContainer = document.getElementById('chat-container');
    const input = document.getElementById('prompt-input');
    let currentAiBubble = null;

    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        send();
      }
    });

    function send() {
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      vscode.postMessage({ type: 'sendMessage', text });
    }

    function triggerAction(command) {
      vscode.postMessage({ type: 'quickAction', command });
    }

    window.addEventListener('message', (event) => {
      const msg = event.data;
      switch (msg.type) {
        case 'addUserMessage': {
          const div = document.createElement('div');
          div.className = 'msg msg-user';
          div.innerHTML = '<div class="msg-header">You</div><div class="msg-bubble">' + escapeHtml(msg.text) + '</div>';
          chatContainer.appendChild(div);
          chatContainer.scrollTop = chatContainer.scrollHeight;
          break;
        }
        case 'startAssistantMessage': {
          const div = document.createElement('div');
          div.className = 'msg msg-ai';
          div.innerHTML = '<div class="msg-header">🦊 Foxy 3.8B</div><div class="msg-bubble"></div>';
          chatContainer.appendChild(div);
          currentAiBubble = div.querySelector('.msg-bubble');
          chatContainer.scrollTop = chatContainer.scrollHeight;
          break;
        }
        case 'appendToken': {
          if (currentAiBubble) {
            currentAiBubble.textContent += msg.token;
            chatContainer.scrollTop = chatContainer.scrollHeight;
          }
          break;
        }
        case 'endAssistantMessage': {
          currentAiBubble = null;
          break;
        }
        case 'showError': {
          const div = document.createElement('div');
          div.style.color = '#ef4444';
          div.style.fontSize = '12px';
          div.style.padding = '8px';
          div.textContent = 'Error: ' + msg.error;
          chatContainer.appendChild(div);
          chatContainer.scrollTop = chatContainer.scrollHeight;
          break;
        }
      }
    });

    function escapeHtml(text) {
      const div = document.createElement('div');
      div.textContent = text;
      return div.innerHTML;
    }
  </script>
</body>
</html>
`;
    }
}
exports.FoxyChatViewProvider = FoxyChatViewProvider;
//# sourceMappingURL=foxyChatView.js.map