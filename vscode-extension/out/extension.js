"use strict";
/**
 * NexusAI — Foxy VS Code Extension Entrypoint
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
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = __importStar(require("vscode"));
const apiClient_1 = require("./apiClient");
const foxyChatView_1 = require("./foxyChatView");
function activate(context) {
    const client = new apiClient_1.NexusAIClient();
    // 1. Register Webview Sidebar Provider
    const provider = new foxyChatView_1.FoxyChatViewProvider(context.extensionUri);
    context.subscriptions.push(vscode.window.registerWebviewViewProvider(foxyChatView_1.FoxyChatViewProvider.viewType, provider));
    // Helper to get active editor code
    function getSelectedOrFileCode() {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage("No active editor found. Please open a code file.");
            return null;
        }
        const selection = editor.selection;
        const selectedText = editor.document.getText(selection).trim();
        const code = selectedText || editor.document.getText();
        const filename = vscode.workspace.asRelativePath(editor.document.uri);
        return { code, filename, selection: selectedText || undefined };
    }
    // Helper to open Foxy chat sidebar
    async function openChatSidebar() {
        await vscode.commands.executeCommand("workbench.view.extension.nexusai-sidebar");
    }
    // 2. Command: Open Foxy Chat
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.openChat", async () => {
        await openChatSidebar();
    }));
    // 3. Command: Explain Selected Code
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.explainCode", async () => {
        const data = getSelectedOrFileCode();
        if (!data)
            return;
        await openChatSidebar();
        provider.sendPromptToChat(`Explain the following code from \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    }));
    // 4. Command: Find Bugs
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.findBugs", async () => {
        const data = getSelectedOrFileCode();
        if (!data)
            return;
        await openChatSidebar();
        provider.sendPromptToChat(`Find potential bugs, edge cases, and runtime issues in \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    }));
    // 5. Command: Generate Tests
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.generateTests", async () => {
        const data = getSelectedOrFileCode();
        if (!data)
            return;
        await openChatSidebar();
        provider.sendPromptToChat(`Generate comprehensive unit tests for \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    }));
    // 6. Command: Analyze Current File
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.analyzeFile", async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage("No active editor found.");
            return;
        }
        const filename = vscode.workspace.asRelativePath(editor.document.uri);
        const code = editor.document.getText();
        await openChatSidebar();
        provider.sendPromptToChat(`Perform a full review and architectural explanation of \`${filename}\`:\n\`\`\`\n${code}\n\`\`\``);
    }));
    // 7. Command: Analyze Workspace Architecture
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.analyzeWorkspace", async () => {
        const folders = vscode.workspace.workspaceFolders;
        if (!folders || folders.length === 0) {
            vscode.window.showWarningMessage("No workspace folder currently opened.");
            return;
        }
        const rootPath = folders[0].uri.fsPath;
        await openChatSidebar();
        vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification,
            title: "NexusAI: Indexing workspace...",
            cancellable: false,
        }, async () => {
            try {
                const indexResult = await client.indexWorkspace(rootPath, folders[0].name);
                provider.sendPromptToChat(`Explain the architecture for workspace '${folders[0].name}' (Indexed ${indexResult.total_files} files, ${indexResult.total_symbols} symbols).`);
            }
            catch (err) {
                vscode.window.showErrorMessage(`Workspace indexing failed: ${err.message}`);
            }
        });
    }));
    // 8. Command: Explain Project Architecture
    context.subscriptions.push(vscode.commands.registerCommand("nexusai.explainArchitecture", async () => {
        await vscode.commands.executeCommand("nexusai.analyzeWorkspace");
    }));
}
function deactivate() { }
//# sourceMappingURL=extension.js.map