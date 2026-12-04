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

export interface DocumentChunk {
  id: string;
  document_id: string;
  content: string;
  chunk_index: number;
  total_chunks: number;
  metadata: Record<string, any>;
}

export interface RetrievalExplorationResponse {
  query: string;
  mode: string;
  top_k: number;
  latency_ms: number;
  total_retrieved: number;
  results: SearchResult[];
}

export interface ConversationItem {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
  messages?: ChatMessageItem[];
}

export interface ChatAttachment {
  document_id?: string;
  id?: string;
  type?: string;
  filename: string;
  file_size?: number;
  file_size_bytes?: number;
  file_extension?: string;
}

export interface ChatMessageItem {
  id: string;
  conversation_id?: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp?: string;
  created_at?: string;
  attachments?: ChatAttachment[];
  citations?: Citation[];
  metadata?: Record<string, any>;
  responseMeta?: {
    latency_ms?: number;
    provider?: string;
    model?: string;
    abstained?: boolean;
    citations?: Citation[];
    verification?: VerificationResult | null;
    cache_hit?: boolean;
    ttft_ms?: number;
  };
}

export interface AdminOverview {
  system_status: string;
  version: string;
  total_requests: number;
  cache_hit_rate: number;
  indexed_vectors: number;
  default_provider: string;
  active_models: Record<string, string>;
}

export interface AdminPerformance {
  total_requests: number;
  cache_hits: number;
  cache_misses: number;
  cache_hit_rate: number;
  avg_model_ttft_ms: number;
  ttft_p50_ms: number;
  ttft_p95_ms: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
}

export interface AdminCaching {
  enabled: boolean;
  cache_entries: number;
  hits: number;
  misses: number;
  total_lookups: number;
  hit_rate: number;
  invalidations: number;
  estimated_calls_avoided: number;
  estimated_savings_usd: number;
}

export interface ComprehensiveBenchmarkReport {
  meta: {
    version: string;
    timestamp: string;
    duration_seconds: number;
    machine: {
      system: string;
      release: string;
      machine: string;
      processor?: string;
      python_version: string;
      cpu_cores: number;
    };
    configuration: Record<string, any>;
  };
  "1_retrieval_quality": {
    total_queries: number;
    dense_retrieval: {
      recall_at_1: number;
      recall_at_3: number;
      precision_at_3: number;
      mrr: number;
      avg_latency_ms: number;
    };
    sparse_bm25_retrieval: {
      recall_at_1: number;
      recall_at_3: number;
      precision_at_3: number;
      mrr: number;
      avg_latency_ms: number;
    };
    hybrid_rrf_retrieval: {
      recall_at_1: number;
      recall_at_3: number;
      precision_at_3: number;
      mrr: number;
      avg_latency_ms: number;
    };
  };
  "2_answer_quality": {
    mean_faithfulness: number;
    mean_citation_precision: number;
    evaluated_answers: number;
  };
  "3_abstention": {
    total_queries: number;
    in_domain_queries: number;
    out_of_domain_queries: number;
    true_abstentions_count: number;
    false_abstentions_count: number;
    false_answers_count: number;
    abstention_accuracy: number;
    out_of_domain_abstention_rate: number;
    in_domain_answer_rate: number;
  };
  "4_model_routing": {
    total_prompts: number;
    correct_classifications: number;
    classification_accuracy: number;
    avg_routing_latency_ms: number;
    user_preference_override_respected: boolean;
  };
  "5_tool_calling": {
    total_tool_tests: number;
    successful_tests: number;
    success_rate: number;
    avg_execution_latency_ms: number;
    test_breakdown: Record<string, { passed: boolean; latency_ms: number }>;
  };
  "6_performance_latency": {
    sample_count: number;
    p50_latency_ms: number;
    p90_latency_ms: number;
    p95_latency_ms: number;
    mean_latency_ms: number;
    min_latency_ms: number;
    max_latency_ms: number;
    avg_retrieval_latency_ms: number;
    throughput_qps: number;
  };
  "7_model_performance": {
    avg_prompt_tokens: number;
    avg_completion_tokens: number;
    avg_total_tokens: number;
  };
  "8_cost_economics": {
    token_basis: {
      prompt_tokens_per_query: number;
      completion_tokens_per_query: number;
    };
    cost_per_1000_queries_usd: {
      local_ollama: number;
      google_gemini_1_5_flash: number;
      openai_gpt_4o_mini: number;
    };
    savings_vs_cloud_per_million_queries_usd: number;
  };
  "9_reliability_resilience": {
    simulated_failure_test: string;
    fallback_engaged: boolean;
    fallback_completed_without_exception: boolean;
    fallback_target_provider: string;
    resilience_recovery_rate: number;
  };
  "10_security_sandboxing": {
    total_security_probes: number;
    exploits_blocked: number;
    security_containment_rate: number;
    details: Record<string, { blocked: boolean }>;
  };
  "11_code_quality": {
    pytest_status: string;
    pytest_output: string;
    ruff_lint_status: string;
    static_analysis_pass: boolean;
  };
}

export interface UserAccount {
  id: string;
  email: string;
  name: string;
  role: string;
  created_at: string;
  updated_at: string;
}

export interface AuthResponse {
  token: string;
  user: UserAccount;
}

export type SpatialWorkspaceId =
  | "chat"
  | "code"
  | "knowledge"
  | "developer"
  | "admin";

export interface CodeSymbolItem {
  name: string;
  kind: string;
  line_number: number;
}

export interface CodeAnalysisResult {
  action: string;
  file_path: string;
  analysis: string;
  language?: string;
  symbols_referenced?: string[];
}

export interface CodeReviewResult {
  filename?: string;
  summary: string;
  issues: Array<{
    severity: string;
    description: string;
    line?: number;
    suggestion?: string;
  }>;
  overall_score?: number;
}

export interface CodePatchResult {
  patch_id: string;
  file_path: string;
  diff: string;
  status: string;
  applied_at?: string;
}


