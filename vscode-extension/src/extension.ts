/**
 * NexusAI — Foxy VS Code Extension Entrypoint
 */

import * as vscode from "vscode";
import { NexusAIClient } from "./apiClient";
import { FoxyChatViewProvider } from "./foxyChatView";

export function activate(context: vscode.ExtensionContext) {
  const client = new NexusAIClient();

  // 1. Register Webview Sidebar Provider
  const provider = new FoxyChatViewProvider(context.extensionUri);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(FoxyChatViewProvider.viewType, provider)
  );

  // Helper to get active editor code
  function getSelectedOrFileCode(): { code: string; filename: string; selection?: string } | null {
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
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.openChat", async () => {
      await openChatSidebar();
    })
  );

  // 3. Command: Explain Selected Code
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.explainCode", async () => {
      const data = getSelectedOrFileCode();
      if (!data) return;
      await openChatSidebar();
      provider.sendPromptToChat(`Explain the following code from \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    })
  );

  // 4. Command: Find Bugs
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.findBugs", async () => {
      const data = getSelectedOrFileCode();
      if (!data) return;
      await openChatSidebar();
      provider.sendPromptToChat(`Find potential bugs, edge cases, and runtime issues in \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    })
  );

  // 5. Command: Generate Tests
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.generateTests", async () => {
      const data = getSelectedOrFileCode();
      if (!data) return;
      await openChatSidebar();
      provider.sendPromptToChat(`Generate comprehensive unit tests for \`${data.filename}\`:\n\`\`\`\n${data.code}\n\`\`\``);
    })
  );

  // 6. Command: Analyze Current File
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.analyzeFile", async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showWarningMessage("No active editor found.");
        return;
      }
      const filename = vscode.workspace.asRelativePath(editor.document.uri);
      const code = editor.document.getText();
      await openChatSidebar();
      provider.sendPromptToChat(`Perform a full review and architectural explanation of \`${filename}\`:\n\`\`\`\n${code}\n\`\`\``);
    })
  );

  // 7. Command: Analyze Workspace Architecture
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.analyzeWorkspace", async () => {
      const folders = vscode.workspace.workspaceFolders;
      if (!folders || folders.length === 0) {
        vscode.window.showWarningMessage("No workspace folder currently opened.");
        return;
      }
      const rootPath = folders[0].uri.fsPath;
      await openChatSidebar();

      vscode.window.withProgress(
        {
          location: vscode.ProgressLocation.Notification,
          title: "NexusAI: Indexing workspace...",
          cancellable: false,
        },
        async () => {
          try {
            const indexResult = await client.indexWorkspace(rootPath, folders[0].name);
            provider.sendPromptToChat(
              `Explain the architecture for workspace '${folders[0].name}' (Indexed ${indexResult.total_files} files, ${indexResult.total_symbols} symbols).`
            );
          } catch (err: any) {
            vscode.window.showErrorMessage(`Workspace indexing failed: ${err.message}`);
          }
        }
      );
    })
  );

  // 8. Command: Explain Project Architecture
  context.subscriptions.push(
    vscode.commands.registerCommand("nexusai.explainArchitecture", async () => {
      await vscode.commands.executeCommand("nexusai.analyzeWorkspace");
    })
  );
}

export function deactivate() {}

