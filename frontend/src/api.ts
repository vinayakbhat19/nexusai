import {
  AgentResponse,
  BenchmarkReport,
  ComprehensiveBenchmarkReport,
  DocumentChunk,
  DocumentsListResponse,
  HealthStatus,
  RAGResponse,
  RetrievalExplorationResponse,
  RoutingDecision,
  ToolResult,
} from "./types";

const BASE_URL = "";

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
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function fetchDocuments(): Promise<DocumentsListResponse> {
  const res = await fetch(`${BASE_URL}/api/documents`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to fetch documents");
  }
  return res.json();
}

export async function deleteDocument(documentId: string): Promise<{ status: string; document_id: string }> {
  const res = await fetch(`${BASE_URL}/api/documents/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to delete document");
  }
  return res.json();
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

