import {
  AdminCaching,
  AdminOverview,
  AdminPerformance,
  AgentResponse,
  BenchmarkReport,
  ComprehensiveBenchmarkReport,
  ConversationItem,
  DocumentChunk,
  DocumentsListResponse,
  HealthStatus,
  RAGResponse,
  RetrievalExplorationResponse,
  RoutingDecision,
  ToolResult,
  UserAccount,
  AuthResponse,
} from "./types";

const BASE_URL = "";

// -----------------------------------------------------------------------------
// Auth & Session Storage
// -----------------------------------------------------------------------------

export function getAuthToken(): string | null {
  return sessionStorage.getItem("nexus_token") || localStorage.getItem("nexus_token");
}

export function setAuthToken(token: string): void {
  sessionStorage.setItem("nexus_token", token);
  localStorage.setItem("nexus_token", token);
}

export function clearAuthToken(): void {
  sessionStorage.removeItem("nexus_token");
  localStorage.removeItem("nexus_token");
}

export function getAuthHeaders(extraHeaders: Record<string, string> = {}): Record<string, string> {
  const token = getAuthToken();
  const headers: Record<string, string> = { ...extraHeaders };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

export async function registerUser(payload: { email: string; password: string; name: string }): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Registration failed");
  }
  const data = await res.json();
  if (data.token) setAuthToken(data.token);
  return data;
}

export async function loginUser(payload: { email: string; password: string }): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Login failed");
  }
  const data = await res.json();
  if (data.token) setAuthToken(data.token);
  return data;
}

export async function loginWithGoogle(payload: { credential?: string; email?: string; name?: string }): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/api/auth/google`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Google sign-in failed");
  }
  const data = await res.json();
  if (data.token) setAuthToken(data.token);
  return data;
}

export async function sendEmailOtp(email: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/auth/otp/send`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to dispatch verification code");
  }
  return res.json();
}

export async function verifyEmailOtp(email: string, code: string): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/api/auth/otp/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, code }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Invalid verification code");
  }
  const data = await res.json();
  if (data.token) setAuthToken(data.token);
  return data;
}

export async function logoutUser(): Promise<void> {
  try {
    await fetch(`${BASE_URL}/api/auth/logout`, {
      method: "POST",
      headers: getAuthHeaders(),
    });
  } finally {
    clearAuthToken();
  }
}

export async function fetchCurrentUser(): Promise<UserAccount> {
  const res = await fetch(`${BASE_URL}/api/auth/me`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error("Failed to authenticate session");
  return res.json();
}

export async function updateUserProfile(name: string): Promise<UserAccount> {
  const res = await fetch(`${BASE_URL}/api/auth/profile`, {
    method: "PATCH",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ name }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to update profile");
  }
  return res.json();
}

export async function changeUserPassword(current_password: string, new_password: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/auth/change-password`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ current_password, new_password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to change password");
  }
  return res.json();
}

export async function deleteUserAccount(): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/auth/account`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to delete account");
  }
  clearAuthToken();
  return res.json();
}

export async function fetchHealth(): Promise<HealthStatus> {
  const res = await fetch(`${BASE_URL}/health`);
  if (!res.ok) throw new Error("Failed to fetch health status");
  return res.json();
}

export async function fetchConfig(): Promise<Record<string, any>> {
  const res = await fetch(`${BASE_URL}/config`);
  if (!res.ok) throw new Error("Failed to fetch configuration");
  return res.json();
}

export async function queryRAG(
  query: string,
  provider?: string,
  verify: boolean = true
): Promise<RAGResponse> {
  const res = await fetch(`${BASE_URL}/api/rag/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      preferred_provider: provider || undefined,
      verify_evidence: verify,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "RAG query failed");
  }
  return res.json();
}

export async function uploadDocument(file: File): Promise<any> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${BASE_URL}/api/documents/upload`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function transcribeAudio(
  audioBlob: Blob,
  filename: string = "recording.webm"
): Promise<{ text: string; engine: string; success: boolean }> {
  const formData = new FormData();
  formData.append("file", audioBlob, filename);

  const res = await fetch(`${BASE_URL}/api/audio/transcribe`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Audio transcription failed");
  }
  return res.json();
}

export async function fetchDocuments(): Promise<DocumentsListResponse> {
  const res = await fetch(`${BASE_URL}/api/documents`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to fetch documents");
  }
  return res.json();
}

export async function deleteDocument(documentId: string): Promise<{ status: string; document_id: string }> {
  const res = await fetch(`${BASE_URL}/api/documents/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to delete document");
  }
  return res.json();
}

export function getDocumentViewUrl(documentId: string): string {
  const token = getAuthToken();
  const url = `${BASE_URL}/api/documents/${encodeURIComponent(documentId)}/view`;
  return token ? `${url}?token=${encodeURIComponent(token)}` : url;
}

export async function runAgentWorkflow(
  task: string,
  maxIterations: number = 5
): Promise<AgentResponse> {
  const res = await fetch(`${BASE_URL}/api/agent/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ task, max_iterations: maxIterations }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Agent workflow execution failed");
  }
  return res.json();
}

export async function executeTool(name: string, args: Record<string, any>): Promise<ToolResult> {
  const res = await fetch(`${BASE_URL}/api/tools/execute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, arguments: args }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Tool execution failed");
  }
  return res.json();
}

export async function routeTask(task: string): Promise<RoutingDecision> {
  const res = await fetch(`${BASE_URL}/api/models/route?task=${encodeURIComponent(task)}`);
  if (!res.ok) throw new Error("Failed to evaluate routing");
  return res.json();
}

export async function runBenchmark(topK: number = 3): Promise<BenchmarkReport> {
  const res = await fetch(`${BASE_URL}/api/eval?top_k=${topK}`);
  if (!res.ok) throw new Error("Evaluation benchmark failed");
  return res.json();
}

export async function fetchDocumentChunks(documentId: string): Promise<DocumentChunk[]> {
  const res = await fetch(`${BASE_URL}/api/documents/${encodeURIComponent(documentId)}/chunks`);
  if (!res.ok) throw new Error("Failed to fetch document chunks");
  return res.json();
}

export async function exploreRetrieval(
  query: string,
  topK: number = 5,
  mode: string = "hybrid"
): Promise<RetrievalExplorationResponse> {
  const params = new URLSearchParams({
    query,
    top_k: topK.toString(),
    mode,
  });
  const res = await fetch(`${BASE_URL}/api/retrieval/explore?${params.toString()}`);
  if (!res.ok) throw new Error("Retrieval exploration failed");
  return res.json();
}

export async function fetchComprehensiveBenchmark(): Promise<ComprehensiveBenchmarkReport> {
  const res = await fetch(`${BASE_URL}/api/benchmark/report`);
  if (!res.ok) throw new Error("Failed to fetch comprehensive benchmark report");
  return res.json();
}

export async function fetchTools(): Promise<any[]> {
  const res = await fetch(`${BASE_URL}/api/tools`);
  if (!res.ok) throw new Error("Failed to fetch registered tools");
  return res.json();
}

// -----------------------------------------------------------------------------
// Unified ChatGPT-Style Conversations & Streaming APIs
// -----------------------------------------------------------------------------

export async function fetchConversations(): Promise<ConversationItem[]> {
  const res = await fetch(`${BASE_URL}/api/conversations`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch conversations");
  return res.json();
}

export async function createConversation(title?: string): Promise<ConversationItem> {
  const res = await fetch(`${BASE_URL}/api/conversations`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error("Failed to create conversation");
  return res.json();
}

export async function fetchConversation(id: string): Promise<ConversationItem> {
  const res = await fetch(`${BASE_URL}/api/conversations/${encodeURIComponent(id)}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch conversation history");
  return res.json();
}

export async function updateConversationTitle(id: string, title: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/conversations/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error("Failed to update conversation title");
  return res.json();
}

export async function deleteConversation(id: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/conversations/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error("Failed to delete conversation");
  return res.json();
}

export async function streamUnifiedChat(
  payload: {
    conversation_id: string;
    query: string;
    attachments?: any[];
    preferred_provider?: string;
    verify_grounding?: boolean;
    temperature?: number;
  },
  onEvent: (event: string, data: any) => void,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/chat/stream`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
    signal,
  });

  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Unified chat stream request failed");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n\n");
    buffer = lines.pop() || "";

    for (const chunk of lines) {
      const trimmed = chunk.trim();
      if (trimmed.startsWith("data: ")) {
        try {
          const parsed = JSON.parse(trimmed.slice(6));
          onEvent(parsed.event, parsed);
        } catch {
          // ignore parsing error
        }
      }
    }
  }
}

export async function loginAdmin(payload: { email: string; password: string }): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/api/auth/admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Administrator authentication failed");
  }
  const data = await res.json();
  if (data.token) setAuthToken(data.token);
  return data;
}

// -----------------------------------------------------------------------------
// Admin-Only APIs (Protected with Admin Role Bearer Token or X-Admin-Key)
// -----------------------------------------------------------------------------

function buildAdminHeaders(adminKey?: string): Record<string, string> {
  const headers = getAuthHeaders();
  if (adminKey && adminKey.trim()) {
    headers["X-Admin-Key"] = adminKey.trim();
  }
  return headers;
}

export async function fetchAdminOverview(adminKey?: string): Promise<AdminOverview> {
  const res = await fetch(`${BASE_URL}/api/admin/overview`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin unauthorized (HTTP ${res.status})`);
  return res.json();
}

export async function fetchAdminPerformance(adminKey?: string): Promise<AdminPerformance> {
  const res = await fetch(`${BASE_URL}/api/admin/performance`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin performance fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function fetchAdminCaching(adminKey?: string): Promise<AdminCaching> {
  const res = await fetch(`${BASE_URL}/api/admin/caching`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin caching fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function fetchAdminEvaluation(adminKey?: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/admin/evaluation`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin evaluation fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function fetchAdminLogs(adminKey?: string): Promise<any[]> {
  const res = await fetch(`${BASE_URL}/api/admin/logs`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin logs fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function fetchAdminUsers(adminKey?: string): Promise<UserAccount[]> {
  const res = await fetch(`${BASE_URL}/api/admin/users`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Admin users fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function updateAdminUserRole(userId: string, role: string, adminKey?: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/admin/users/${userId}/role`, {
    method: "POST",
    headers: buildAdminHeaders(adminKey),
    body: JSON.stringify({ role }),
  });
  if (!res.ok) throw new Error(`Failed to update user role (HTTP ${res.status})`);
  return res.json();
}

// -----------------------------------------------------------------------------
// Developer API Keys
// -----------------------------------------------------------------------------

export async function fetchApiKeys(): Promise<any[]> {
  const res = await fetch(`${BASE_URL}/api/auth/api-keys`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error(`Failed to fetch API keys (HTTP ${res.status})`);
  return res.json();
}

export async function createApiKey(name: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/auth/api-keys`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error(`Failed to create API key (HTTP ${res.status})`);
  return res.json();
}

export async function revokeApiKey(keyId: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/auth/api-keys/${keyId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error(`Failed to revoke API key (HTTP ${res.status})`);
  return res.json();
}

// -----------------------------------------------------------------------------
// Admin Code Intelligence
// -----------------------------------------------------------------------------

export async function fetchAdminCodeIntelligence(adminKey?: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/admin/code-intelligence`, {
    headers: buildAdminHeaders(adminKey),
  });
  if (!res.ok) throw new Error(`Failed to fetch code intelligence metrics (HTTP ${res.status})`);
  return res.json();
}

// -----------------------------------------------------------------------------
// Code Intelligence API
// -----------------------------------------------------------------------------

export async function indexCodeWorkspace(workspace_path?: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/index`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ workspace_path: workspace_path || "." }),
  });
  if (!res.ok) throw new Error(`Code indexing failed (HTTP ${res.status})`);
  return res.json();
}

export async function fetchWorkspaceIndex(workspaceId: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/index/${workspaceId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error(`Workspace index fetch failed (HTTP ${res.status})`);
  return res.json();
}

export async function analyzeCode(payload: {
  file_path: string;
  selected_code?: string;
  action?: string;
  user_intent?: string;
}): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/analyze`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Code analysis failed (HTTP ${res.status})`);
  return res.json();
}

export async function reviewCodeSnippet(payload: {
  code: string;
  filename?: string;
}): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/review`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Code review failed (HTTP ${res.status})`);
  return res.json();
}

export async function proposeCodePatch(payload: {
  file_path: string;
  instructions: string;
}): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/patch`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Patch proposal failed (HTTP ${res.status})`);
  return res.json();
}

export async function approveCodePatch(patchId: string): Promise<any> {
  const res = await fetch(`${BASE_URL}/api/code/patch/${patchId}/approve`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({}),
  });
  if (!res.ok) throw new Error(`Patch approval failed (HTTP ${res.status})`);
  return res.json();
}

