import React, { useState, useEffect } from "react";
import {
  MessageSquare,
  FileText,
  Cpu,
  BarChart2,
  Upload,
  CheckCircle,
  AlertTriangle,
  Play,
  Search,
  Check,
  ShieldAlert,
  ArrowRight,
  Calculator,
  Code,
  Database,
  Trash2,
  RefreshCw,
} from "lucide-react";
import {
  fetchHealth,
  queryRAG,
  uploadDocument,
  fetchDocuments,
  deleteDocument,
  runAgentWorkflow,
  routeTask,
  runBenchmark,
  executeTool
} from "./api";
import {
  RAGResponse,
  AgentResponse,
  RoutingDecision,
  BenchmarkReport,
  HealthStatus,
  DocumentSummary
} from "./types";

export default function App() {
  const [activeTab, setActiveTab] = useState<"rag" | "docs" | "agent" | "eval">("rag");
  const [health, setHealth] = useState<HealthStatus | null>(null);

  // RAG State
  const [ragQuery, setRagQuery] = useState("");
  const [ragProvider, setRagProvider] = useState("");
  const [verifyEvidence, setVerifyEvidence] = useState(true);
  const [ragLoading, setRagLoading] = useState(false);
  const [ragResult, setRagResult] = useState<RAGResponse | null>(null);
  const [ragError, setRagError] = useState<string | null>(null);

  // Document Upload & Management State
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadLoading, setUploadLoading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [docsLoading, setDocsLoading] = useState(false);

  // Agent State
  const [agentTask, setAgentTask] = useState("Search indexed documents and summarize key capabilities.");
  const [agentLoading, setAgentLoading] = useState(false);
  const [agentResult, setAgentResult] = useState<AgentResponse | null>(null);
  const [agentError, setAgentError] = useState<string | null>(null);

  // Routing & Benchmark State
  const [routingPrompt, setRoutingPrompt] = useState("Compare quarterly revenue trends in financial CSV");
  const [routingDecision, setRoutingDecision] = useState<RoutingDecision | null>(null);
  const [routingLoading, setRoutingLoading] = useState(false);

  const [benchmarkLoading, setBenchmarkLoading] = useState(false);
  const [benchmarkReport, setBenchmarkReport] = useState<BenchmarkReport | null>(null);

  // Tool Direct Execution State
  const [calcExpr, setCalcExpr] = useState("sqrt(144) * 5 + 40");
  const [calcResult, setCalcResult] = useState<any>(null);

  useEffect(() => {
    loadHealth();
    loadDocuments();
  }, []);

  async function loadHealth() {
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch {
      // Backend may be starting up
    }
  }

  async function loadDocuments() {
    setDocsLoading(true);
    try {
      const data = await fetchDocuments();
      setDocuments(data.documents);
      loadHealth();
    } catch (err: any) {
      console.error("Failed to load documents:", err);
    } finally {
      setDocsLoading(false);
    }
  }

  async function handleDeleteDocument(documentId: string, filename: string) {
    if (!window.confirm(`Delete document "${filename}" from the vector store and BM25 index?`)) return;
    try {
      await deleteDocument(documentId);
      await loadDocuments();
    } catch (err: any) {
      alert("Failed to delete document: " + err.message);
    }
  }

  async function handleQueryRAG(e: React.FormEvent) {
    e.preventDefault();
    if (!ragQuery.trim()) return;

    setRagLoading(true);
    setRagError(null);
    try {
      const res = await queryRAG(ragQuery, ragProvider || undefined, verifyEvidence);
      setRagResult(res);
      loadHealth();
    } catch (err: any) {
      setRagError(err.message);
    } finally {
      setRagLoading(false);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile) return;

    setUploadLoading(true);
    setUploadMessage(null);
    try {
      const res = await uploadDocument(uploadFile);
      setUploadMessage(`Successfully parsed ${res.documents_parsed} docs and indexed ${res.chunks_indexed} chunks!`);
      setUploadFile(null);
      await loadDocuments();
    } catch (err: any) {
      setUploadMessage(`Upload error: ${err.message}`);
    } finally {
      setUploadLoading(false);
    }
  }

  async function handleRunAgent(e: React.FormEvent) {
    e.preventDefault();
    if (!agentTask.trim()) return;

    setAgentLoading(true);
    setAgentError(null);
    try {
      const res = await runAgentWorkflow(agentTask);
      setAgentResult(res);
    } catch (err: any) {
      setAgentError(err.message);
    } finally {
      setAgentLoading(false);
    }
  }

  async function handleTestRoute() {
    if (!routingPrompt.trim()) return;
    setRoutingLoading(true);
    try {
      const res = await routeTask(routingPrompt);
      setRoutingDecision(res);
    } catch (err: any) {
      alert("Routing evaluation error: " + err.message);
    } finally {
      setRoutingLoading(false);
    }
  }

  async function handleRunBenchmark() {
    setBenchmarkLoading(true);
    try {
      const res = await runBenchmark(3);
      setBenchmarkReport(res);
    } catch (err: any) {
      alert("Benchmark error: " + err.message);
    } finally {
      setBenchmarkLoading(false);
    }
  }

  async function handleTestCalc() {
    try {
      const res = await executeTool("calculator", { expression: calcExpr });
      setCalcResult(res);
    } catch (err: any) {
      setCalcResult({ success: false, error: err.message });
    }
  }

  return (
    <div className="container">
      {/* Header */}
      <header className="header">
        <div className="logo-container">
          <div className="logo-icon">N</div>
          <div className="logo-text">
            <h1>NexusAI</h1>
            <p>Multi-Model RAG, Intelligent Routing, and Tool-Calling Platform</p>
          </div>
        </div>
        <div className="status-badge">
          <span className="status-dot"></span>
          <span>
            {health ? (
              <>
                <strong>{health.vector_store.indexed_vectors}</strong> Vectors Indexed |{" "}
                Default: <strong>{health.default_provider}</strong>
              </>
            ) : (
              "Connecting to backend..."
            )}
          </span>
        </div>
      </header>

      {/* Tabs */}
      <nav className="tabs-nav">
        <button
          className={`tab-btn ${activeTab === "rag" ? "active" : ""}`}
          onClick={() => setActiveTab("rag")}
        >
          <MessageSquare size={16} /> RAG & Research
        </button>
        <button
          className={`tab-btn ${activeTab === "docs" ? "active" : ""}`}
          onClick={() => setActiveTab("docs")}
        >
          <FileText size={16} /> Documents & Knowledge
        </button>
        <button
          className={`tab-btn ${activeTab === "agent" ? "active" : ""}`}
          onClick={() => setActiveTab("agent")}
        >
          <Cpu size={16} /> Autonomous Agent
        </button>
        <button
          className={`tab-btn ${activeTab === "eval" ? "active" : ""}`}
          onClick={() => setActiveTab("eval")}
        >
          <BarChart2 size={16} /> Routing & Evaluation
        </button>
      </nav>

      {/* Tab 1: RAG & Research */}
      {activeTab === "rag" && (
        <div>
          <div className="card">
            <h2 className="card-title">
              <Search size={18} color="#3b82f6" /> Evidence-Grounded Document Q&A
            </h2>
            <form onSubmit={handleQueryRAG}>
              <div style={{ display: "flex", gap: "10px", marginBottom: "12px" }}>
                <input
                  type="text"
                  placeholder="Ask a question about uploaded documents (e.g. 'What are the system requirements?')..."
                  value={ragQuery}
                  onChange={(e) => setRagQuery(e.target.value)}
                  style={{ flex: 1 }}
                />
                <select
                  value={ragProvider}
                  onChange={(e) => setRagProvider(e.target.value)}
                  style={{ width: "160px" }}
                >
                  <option value="">Auto Router</option>
                  <option value="ollama">Ollama (Local)</option>
                  <option value="gemini">Gemini (Cloud)</option>
                  <option value="openai">OpenAI (Cloud)</option>
                  <option value="mock">Mock Engine</option>
                </select>
                <button type="submit" className="btn-primary" disabled={ragLoading}>
                  {ragLoading ? "Searching..." : "Research"}
                </button>
              </div>

              <div style={{ display: "flex", gap: "16px", fontSize: "13px", color: "#94a3b8" }}>
                <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={verifyEvidence}
                    onChange={(e) => setVerifyEvidence(e.target.checked)}
                  />
                  Verify Groundedness
                </label>
                <span>Hybrid Search: Dense Vector + BM25 RRF Enabled</span>
              </div>

              {!health?.default_provider || (
                <div style={{ marginTop: "12px", padding: "8px 12px", background: "rgba(59, 130, 246, 0.08)", border: "1px solid rgba(59, 130, 246, 0.2)", borderRadius: "6px", fontSize: "12px", color: "#93c5fd" }}>
                  💡 <strong>Tip:</strong> For dynamic generative answers, start <code>ollama run llama3.2</code> locally, or add your <code>GEMINI_API_KEY</code> to <code>nexusai/.env</code>.
                </div>
              )}
            </form>

            {ragError && (
              <div style={{ marginTop: "16px", padding: "12px", background: "#ef444420", border: "1px solid #ef4444", borderRadius: "6px", color: "#fca5a5", fontSize: "13px" }}>
                <AlertTriangle size={16} style={{ verticalAlign: "middle", marginRight: "6px" }} />
                {ragError}
              </div>
            )}
          </div>

          {ragResult && (
            <div className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                <h3 style={{ fontSize: "16px", fontWeight: "600" }}>Synthesized Answer</h3>
                <div style={{ fontSize: "12px", color: "#94a3b8" }}>
                  Latency: <strong>{ragResult.latency_ms} ms</strong> | Model:{" "}
                  <strong>{ragResult.routing?.selected_model || "default"}</strong>
                </div>
              </div>

              {ragResult.abstained && (
                <div style={{ padding: "12px", background: "#f59e0b20", border: "1px solid #f59e0b", borderRadius: "6px", color: "#fcd34d", marginBottom: "16px", fontSize: "14px" }}>
                  <ShieldAlert size={16} style={{ verticalAlign: "middle", marginRight: "6px" }} />
                  <strong>Notice:</strong> The system abstained because the retrieved documents did not provide sufficient factual evidence.
                </div>
              )}

              <p style={{ whiteSpace: "pre-wrap", lineHeight: "1.7", fontSize: "15px", marginBottom: "16px" }}>
                {ragResult.answer}
              </p>

              {/* Citations */}
              {ragResult.citations.length > 0 && (
                <div style={{ marginBottom: "16px" }}>
                  <div style={{ fontSize: "12px", color: "#94a3b8", textTransform: "uppercase", marginBottom: "8px", fontWeight: "600" }}>
                    Verified Evidence Citations:
                  </div>
                  {ragResult.citations.map((cite, i) => (
                    <div key={i} className="citation-pill">
                      [Source {i + 1}] {cite.source} {cite.page ? `(p. ${cite.page})` : ""}: "{cite.snippet}"
                    </div>
                  ))}
                </div>
              )}

              {/* Verification Assessment */}
              {ragResult.verification && (
                <div className="evidence-box">
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: "600", marginBottom: "4px" }}>
                    {ragResult.verification.is_supported ? (
                      <CheckCircle size={16} color="#10b981" />
                    ) : (
                      <AlertTriangle size={16} color="#f59e0b" />
                    )}
                    <span>
                      Groundedness Score: {(ragResult.verification.confidence_score * 100).toFixed(0)}%{" "}
                      ({ragResult.verification.is_supported ? "Verified Grounded" : "Partial Grounding"})
                    </span>
                  </div>
                  <div style={{ color: "#94a3b8", fontSize: "12px" }}>
                    {ragResult.verification.explanation}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Document Management */}
      {activeTab === "docs" && (
        <div>
          <div className="card">
            <h2 className="card-title">
              <Upload size={18} color="#10b981" /> Ingest & Normalize Documents
            </h2>
            <p style={{ fontSize: "14px", color: "#94a3b8", marginBottom: "16px" }}>
              Upload local documents (.pdf, .txt, .md, .docx, .csv) to extract text, preserve page metadata,
              apply recursive chunking, compute embeddings, and index into persistent Qdrant storage.
            </p>

            <form onSubmit={handleUpload}>
              <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
                <input
                  type="file"
                  accept=".pdf,.txt,.md,.markdown,.docx,.csv"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                />
                <button type="submit" className="btn-primary" disabled={!uploadFile || uploadLoading}>
                  {uploadLoading ? "Indexing..." : "Upload & Index"}
                </button>
              </div>
            </form>

            {uploadMessage && (
              <div style={{ marginTop: "16px", padding: "12px", background: "#10b98120", border: "1px solid #10b981", borderRadius: "6px", color: "#6ee7b7", fontSize: "13px" }}>
                <Check size={16} style={{ verticalAlign: "middle", marginRight: "6px" }} />
                {uploadMessage}
              </div>
            )}
          </div>

          <div className="metric-grid">
            <div className="metric-card">
              <div className="metric-lbl">Vector Store Backend</div>
              <div className="metric-val" style={{ fontSize: "18px" }}>
                {health?.vector_store.backend || "Qdrant"}
              </div>
            </div>
            <div className="metric-card">
              <div className="metric-lbl">Indexed Vectors</div>
              <div className="metric-val">{health?.vector_store.indexed_vectors ?? 0}</div>
            </div>
            <div className="metric-card">
              <div className="metric-lbl">Indexed Documents</div>
              <div className="metric-val">{documents.length}</div>
            </div>
            <div className="metric-card">
              <div className="metric-lbl">Supported Formats</div>
              <div className="metric-val" style={{ fontSize: "16px" }}>PDF, TXT, MD, DOCX, CSV</div>
            </div>
          </div>

          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
              <h2 className="card-title" style={{ margin: 0 }}>
                <Database size={18} color="#3b82f6" /> Indexed Document Corpus
              </h2>
              <button
                className="btn-secondary"
                onClick={loadDocuments}
                disabled={docsLoading}
                style={{ padding: "6px 12px", fontSize: "12px" }}
              >
                <RefreshCw size={13} style={{ animation: docsLoading ? "spin 1s linear infinite" : "none" }} />
                {docsLoading ? "Refreshing..." : "Refresh"}
              </button>
            </div>

            {documents.length === 0 ? (
              <div style={{ padding: "32px", textAlign: "center", color: "#64748b", background: "rgba(255, 255, 255, 0.02)", borderRadius: "8px" }}>
                <FileText size={36} style={{ margin: "0 auto 12px auto", opacity: 0.5 }} />
                <p style={{ fontWeight: 500, color: "#94a3b8" }}>No documents indexed yet</p>
                <p style={{ fontSize: "12px", marginTop: "4px" }}>Upload a PDF, TXT, MD, DOCX, or CSV file above to populate the knowledge base.</p>
              </div>
            ) : (
              <div className="data-table-container">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Document</th>
                      <th>Type</th>
                      <th>Chunks</th>
                      <th>Characters</th>
                      <th>Document ID</th>
                      <th style={{ textAlign: "right" }}>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {documents.map((doc) => (
                      <tr key={doc.document_id}>
                        <td>
                          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 500 }}>
                            <FileText size={16} color="#3b82f6" />
                            <span>{doc.filename}</span>
                          </div>
                          {doc.sample_content && (
                            <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px", maxWidth: "320px", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                              {doc.sample_content}
                            </div>
                          )}
                        </td>
                        <td>
                          <span className="badge">{doc.doc_type}</span>
                        </td>
                        <td style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}>
                          {doc.total_chunks}
                        </td>
                        <td style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}>
                          {doc.total_chars.toLocaleString()}
                        </td>
                        <td>
                          <code style={{ fontSize: "11px", color: "#94a3b8", background: "rgba(255, 255, 255, 0.04)", padding: "2px 6px", borderRadius: "4px" }}>
                            {doc.document_id.slice(0, 12)}...
                          </code>
                        </td>
                        <td style={{ textAlign: "right" }}>
                          <button
                            className="btn-danger"
                            onClick={() => handleDeleteDocument(doc.document_id, doc.filename)}
                            title="Delete document and its indexed vectors"
                          >
                            <Trash2 size={13} />
                            <span>Delete</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 3: Autonomous Agent */}
      {activeTab === "agent" && (
        <div>
          <div className="card">
            <h2 className="card-title">
              <Cpu size={18} color="#8b5cf6" /> Bounded LangGraph Multi-Step Agent
            </h2>
            <p style={{ fontSize: "14px", color: "#94a3b8", marginBottom: "16px" }}>
              Coordinates reasoning, tool calling (Calculator, Document Search, CSV Analysis, Codebase Search),
              and loop prevention within a bounded execution graph.
            </p>

            <form onSubmit={handleRunAgent}>
              <div style={{ display: "flex", gap: "10px", marginBottom: "12px" }}>
                <input
                  type="text"
                  value={agentTask}
                  onChange={(e) => setAgentTask(e.target.value)}
                  placeholder="Enter a task (e.g. 'Calculate 450 * 12 then search for revenue summary')..."
                  style={{ flex: 1 }}
                />
                <button type="submit" className="btn-primary" disabled={agentLoading}>
                  {agentLoading ? "Executing Steps..." : "Run Agent"}
                </button>
              </div>
            </form>

            {agentError && (
              <div style={{ padding: "12px", background: "#ef444420", border: "1px solid #ef4444", borderRadius: "6px", color: "#fca5a5", fontSize: "13px" }}>
                {agentError}
              </div>
            )}
          </div>

          {agentResult && (
            <div className="card">
              <h3 style={{ fontSize: "16px", fontWeight: "600", marginBottom: "8px" }}>Agent Final Outcome</h3>
              <p style={{ fontSize: "15px", whiteSpace: "pre-wrap", marginBottom: "20px", color: "#e2e8f0" }}>
                {agentResult.output}
              </p>

              <h4 style={{ fontSize: "14px", fontWeight: "600", color: "#94a3b8", marginBottom: "12px" }}>
                Execution Trace ({agentResult.steps.length} Steps)
              </h4>

              {agentResult.steps.map((s, idx) => (
                <div key={idx} style={{ background: "#131a26", border: "1px solid #24324d", borderRadius: "6px", padding: "12px", marginBottom: "10px", fontSize: "13px" }}>
                  {s.thought && (
                    <div style={{ color: "#93c5fd", marginBottom: "6px" }}>
                      <strong>Thought:</strong> {s.thought}
                    </div>
                  )}
                  {s.action && (
                    <div style={{ color: "#c084fc", marginBottom: "6px" }}>
                      <strong>Action:</strong> <code>{s.action}</code> ({JSON.stringify(s.action_input)})
                    </div>
                  )}
                  {s.observation && (
                    <div style={{ color: "#a7f3d0", fontFamily: "var(--font-mono)", fontSize: "12px", background: "#0b0f17", padding: "8px", borderRadius: "4px" }}>
                      <strong>Observation:</strong> {s.observation}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Quick Tool Playground */}
          <div className="card">
            <h3 className="card-title">
              <Calculator size={18} color="#f59e0b" /> Safe Mathematical Calculator Tool Playground
            </h3>
            <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
              <input
                type="text"
                value={calcExpr}
                onChange={(e) => setCalcExpr(e.target.value)}
                placeholder="Expression (e.g. 'sqrt(144) + 10')"
                style={{ flex: 1 }}
              />
              <button onClick={handleTestCalc} className="btn-secondary">
                Evaluate
              </button>
            </div>
            {calcResult && (
              <div style={{ marginTop: "12px", fontSize: "13px", fontFamily: "var(--font-mono)" }}>
                Output: <strong>{JSON.stringify(calcResult.output ?? calcResult.error)}</strong> (
                {calcResult.execution_time_ms} ms)
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 4: Routing & Evaluation */}
      {activeTab === "eval" && (
        <div>
          {/* Explainable Router */}
          <div className="card">
            <h2 className="card-title">
              <ArrowRight size={18} color="#06b6d4" /> Explainable Model Router Policy
            </h2>
            <p style={{ fontSize: "14px", color: "#94a3b8", marginBottom: "12px" }}>
              Evaluates task complexity, requirements, and model capabilities to select optimal provider.
            </p>
            <div style={{ display: "flex", gap: "10px", marginBottom: "16px" }}>
              <input
                type="text"
                value={routingPrompt}
                onChange={(e) => setRoutingPrompt(e.target.value)}
                style={{ flex: 1 }}
              />
              <button onClick={handleTestRoute} className="btn-primary" disabled={routingLoading}>
                {routingLoading ? "Evaluating..." : "Evaluate Route"}
              </button>
            </div>

            {routingDecision && (
              <div style={{ background: "#131a26", padding: "16px", borderRadius: "6px", border: "1px solid #24324d", fontSize: "14px" }}>
                <div style={{ display: "flex", gap: "20px", marginBottom: "8px" }}>
                  <div>Task: <strong>{routingDecision.task_type}</strong></div>
                  <div>Provider: <strong style={{ color: "#3b82f6" }}>{routingDecision.selected_provider}</strong></div>
                  <div>Model: <strong>{routingDecision.selected_model}</strong></div>
                  <div>Confidence: <strong>{(routingDecision.confidence * 100).toFixed(0)}%</strong></div>
                </div>
                <div style={{ color: "#94a3b8", fontSize: "13px" }}>
                  <strong>Reasoning:</strong> {routingDecision.reason}
                </div>
              </div>
            )}
          </div>

          {/* Benchmark Suite */}
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
              <div>
                <h2 className="card-title" style={{ marginBottom: "4px" }}>
                  <BarChart2 size={18} color="#10b981" /> RAG & Retrieval Evaluation Benchmark
                </h2>
                <p style={{ fontSize: "14px", color: "#94a3b8" }}>
                  Runs deterministic test suite measuring Recall@K, Precision@K, Abstention Accuracy, and Faithfulness.
                </p>
              </div>
              <button onClick={handleRunBenchmark} className="btn-primary" disabled={benchmarkLoading}>
                <Play size={14} /> {benchmarkLoading ? "Benchmarking..." : "Run Benchmark"}
              </button>
            </div>

            {benchmarkReport && (
              <div>
                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-lbl">Mean Recall@3</div>
                    <div className="metric-val">{(benchmarkReport.mean_recall * 100).toFixed(1)}%</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-lbl">Abstention Accuracy</div>
                    <div className="metric-val">{(benchmarkReport.abstention_accuracy * 100).toFixed(1)}%</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-lbl">Mean Faithfulness</div>
                    <div className="metric-val">{(benchmarkReport.mean_faithfulness * 100).toFixed(1)}%</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-lbl">Avg Latency</div>
                    <div className="metric-val">{benchmarkReport.mean_latency_ms.toFixed(1)} ms</div>
                  </div>
                </div>

                <table style={{ width: "100%", fontSize: "13px", borderCollapse: "collapse", marginTop: "16px" }}>
                  <thead>
                    <tr style={{ textAlign: "left", borderBottom: "1px solid #24324d", color: "#94a3b8" }}>
                      <th style={{ padding: "8px" }}>Query</th>
                      <th style={{ padding: "8px" }}>Status</th>
                      <th style={{ padding: "8px" }}>Recall</th>
                      <th style={{ padding: "8px" }}>Faithfulness</th>
                      <th style={{ padding: "8px" }}>Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarkReport.sample_details.map((s, idx) => (
                      <tr key={idx} style={{ borderBottom: "1px solid #182234" }}>
                        <td style={{ padding: "8px" }}>{s.query}</td>
                        <td style={{ padding: "8px" }}>
                          <span style={{ color: s.abstained ? "#f59e0b" : "#10b981", fontWeight: "600" }}>
                            {s.abstained ? "ABSTAINED" : "ANSWERED"}
                          </span>
                        </td>
                        <td style={{ padding: "8px" }}>{(s.recall * 100).toFixed(0)}%</td>
                        <td style={{ padding: "8px" }}>{(s.faithfulness * 100).toFixed(0)}%</td>
                        <td style={{ padding: "8px" }}>{s.latency_ms.toFixed(1)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

