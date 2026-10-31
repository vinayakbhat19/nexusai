export interface Citation {
  source: string;
  chunk_id: string;
  page?: number | null;
  snippet: string;
}

export interface SearchResult {
  chunk: {
    id: string;
    document_id: string;
    content: string;
    chunk_index: number;
    total_chunks: number;
    metadata: Record<string, any>;
  };
  score: number;
  retrieval_type: string;
}

export interface VerificationResult {
  is_supported: boolean;
  confidence_score: number;
  explanation: string;
  supported_claims: string[];
  unsupported_claims: string[];
}

export interface RoutingDecision {
  task_type: string;
  selected_provider: string;
  selected_model: string;
  reason: string;
  confidence: number;
}

export interface RAGResponse {
  query: string;
  answer: string;
  citations: Citation[];
  retrieved_chunks: SearchResult[];
  verification?: VerificationResult | null;
  routing?: RoutingDecision | null;
  latency_ms: number;
  abstained: boolean;
}

export interface AgentStep {
  thought?: string | null;
  action?: string | null;
  action_input?: any;
  observation?: string | null;
}

export interface AgentResponse {
  output: string;
  steps: AgentStep[];
  metadata: {
    iterations?: number;
    abstained?: boolean;
    tool_results_count?: number;
  };
}

export interface ToolResult {
  tool_name: string;
  success: boolean;
  output?: any;
  error?: string | null;
  execution_time_ms: number;
}

export interface BenchmarkReport {
  total_samples: number;
  mean_recall: number;
  mean_precision: number;
  abstention_accuracy: number;
  mean_faithfulness: number;
  mean_latency_ms: number;
  sample_details: Array<{
    query: string;
    abstained: boolean;
    expected_abstain: boolean;
    recall: number;
    precision: number;
    faithfulness: number;
    latency_ms: number;
  }>;
}

export interface HealthStatus {
  status: string;
  version: string;
  environment: string;
  vector_store: {
    backend: string;
    indexed_vectors: number;
  };
  default_provider: string;
}

export interface DocumentSummary {
  document_id: string;
  filename: string;
  doc_type: string;
  source: string;
  total_chunks: number;
  total_chars: number;
  sample_content?: string;
}

export interface DocumentsListResponse {
  total_vectors: number;
  collection_name: string;
  total_documents: number;
  documents: DocumentSummary[];
}


