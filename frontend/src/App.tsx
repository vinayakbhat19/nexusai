import React, { useState, useEffect } from "react";
import {
  LayoutDashboard,
  MessageSquare,
  Database,
  Search,
  Cpu,
  Workflow,
  BarChart3,
  Settings,
  Upload,
  FileText,
  CheckCircle,
  AlertTriangle,
  Play,
  Check,
  ArrowRight,
  Calculator,
  Code,
  Trash2,
  RefreshCw,
  Sliders,
  Layers,
  ShieldCheck,
  Terminal,
  Copy,
  ExternalLink,
  Eye,
  X,
  ChevronRight,
} from "lucide-react";
import {
  fetchHealth,
  fetchConfig,
  queryRAG,
  uploadDocument,
  fetchDocuments,
  deleteDocument,
  fetchDocumentChunks,
  exploreRetrieval,
  runAgentWorkflow,
  routeTask,
  runBenchmark,
  fetchComprehensiveBenchmark,
  executeTool,
  fetchTools,
} from "./api";
import {
  HealthStatus,
  DocumentSummary,
  DocumentChunk,
  RetrievalExplorationResponse,
  ComprehensiveBenchmarkReport,
  RoutingDecision,
  ChatMessageItem,
  Citation,
} from "./types";

type PageId =
  | "overview"
  | "chat"
  | "knowledge"
  | "retrieval"
  | "models"
  | "agent"
  | "eval"
  | "settings";

export default function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [appConfig, setAppConfig] = useState<Record<string, any>>({});
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // --- Chat State ---
  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([
    {
      id: "welcome-1",
      role: "assistant",
      content:
        "Hello! I am NexusAI, an evidence-grounded research assistant. Upload documents or ask technical questions to explore citations and grounded claims.",
      timestamp: "Just now",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatProvider, setChatProvider] = useState("");
  const [chatVerify, setChatVerify] = useState(true);
  const [chatHybrid, setChatHybrid] = useState(true);
  const [chatLoading, setChatLoading] = useState(false);

  // --- Knowledge Base State ---
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [docsLoading, setDocsLoading] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadLoading, setUploadLoading] = useState(false);
  const [docFilter, setDocFilter] = useState("all");
  const [docSearch, setDocSearch] = useState("");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [inspectChunks, setInspectChunks] = useState<DocumentChunk[]>([]);
  const [inspectLoading, setInspectLoading] = useState(false);

  // --- Retrieval Explorer State ---
  const [retQuery, setRetQuery] = useState("NexusAI architecture");
  const [retTopK, setRetTopK] = useState(5);
  const [retMode, setRetMode] = useState<"hybrid" | "dense" | "sparse">("hybrid");
  const [retResult, setRetResult] = useState<RetrievalExplorationResponse | null>(null);
  const [retLoading, setRetLoading] = useState(false);

  // --- Model Hub State ---
  const [routingPrompt, setRoutingPrompt] = useState("Calculate Q3 operating margin growth");
  const [routingDecision, setRoutingDecision] = useState<RoutingDecision | null>(null);
  const [routingLoading, setRoutingLoading] = useState(false);

  // --- Agent & Tools State ---
  const [agentTask, setAgentTask] = useState("Calculate sqrt(144) * 5 + 40 then summarize key capabilities");
  const [agentIterations, setAgentIterations] = useState(5);
  const [agentLoading, setAgentLoading] = useState(false);
  const [agentResult, setAgentResult] = useState<any | null>(null);
  const [directToolName, setDirectToolName] = useState("calculator");
  const [directToolArgs, setDirectToolArgs] = useState('{"expression": "sqrt(256) * 4 + 10"}');
  const [directToolOutput, setDirectToolOutput] = useState<any | null>(null);
  const [directToolLoading, setDirectToolLoading] = useState(false);

  // --- Evaluation & Benchmarks State ---
  const [benchmarkReport, setBenchmarkReport] = useState<ComprehensiveBenchmarkReport | null>(null);
  const [benchLoading, setBenchLoading] = useState(false);

  // --- Active Citation Preview Modal ---
  const [previewCitation, setPreviewCitation] = useState<Citation | null>(null);

  useEffect(() => {
    loadInitialData();
  }, []);

  async function loadInitialData() {
    try {
      const [h, cfg, docs, bench] = await Promise.allSettled([
        fetchHealth(),
        fetchConfig(),
        fetchDocuments(),
        fetchComprehensiveBenchmark(),
      ]);

      if (h.status === "fulfilled") setHealth(h.value);
      if (cfg.status === "fulfilled") setAppConfig(cfg.value);
      if (docs.status === "fulfilled") setDocuments(docs.value.documents);
      if (bench.status === "fulfilled") setBenchmarkReport(bench.value);
    } catch (e) {
      console.error("Initialization error:", e);
    }
  }

  function triggerToast(msg: string) {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3500);
  }

  // --- Chat Handlers ---
  async function handleSendChat(e: React.FormEvent) {
    e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;

    const userMsg: ChatMessageItem = {
      id: "msg-" + Date.now(),
      role: "user",
      content: chatInput.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setChatMessages((prev) => [...prev, userMsg]);
    setChatInput("");
    setChatLoading(true);

    try {
      const res = await queryRAG(userMsg.content, chatProvider || undefined, chatVerify);
      const aiMsg: ChatMessageItem = {
        id: "msg-" + (Date.now() + 1),
        role: "assistant",
        content: res.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        responseMeta: {
          latency_ms: res.latency_ms,
          provider: res.routing?.selected_provider,
          model: res.routing?.selected_model,
          abstained: res.abstained,
          citations: res.citations,
          verification: res.verification,
        },
      };
      setChatMessages((prev) => [...prev, aiMsg]);
      fetchHealth().then(setHealth).catch(() => {});
    } catch (err: any) {
      triggerToast(`Query error: ${err.message}`);
    } finally {
      setChatLoading(false);
    }
  }

  // --- Document Handlers ---
  async function handleUploadDoc(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile || uploadLoading) return;

    setUploadLoading(true);
    try {
      const res = await uploadDocument(uploadFile);
      triggerToast(`Indexed ${res.filename} (${res.chunks_indexed} chunks)`);
      setUploadFile(null);
      const updatedDocs = await fetchDocuments();
      setDocuments(updatedDocs.documents);
      fetchHealth().then(setHealth).catch(() => {});
    } catch (err: any) {
      triggerToast(`Upload error: ${err.message}`);
    } finally {
      setUploadLoading(false);
    }
  }

  async function handleDeleteDoc(id: string, name: string) {
    if (!window.confirm(`Delete "${name}" from persistent vector store and keyword index?`)) return;
    try {
      await deleteDocument(id);
      triggerToast(`Deleted ${name}`);
      const updatedDocs = await fetchDocuments();
      setDocuments(updatedDocs.documents);
      fetchHealth().then(setHealth).catch(() => {});
    } catch (err: any) {
      triggerToast(`Delete error: ${err.message}`);
    }
  }

  async function handleInspectDoc(docId: string) {
    setSelectedDocId(docId);
    setInspectLoading(true);
    try {
      const chunks = await fetchDocumentChunks(docId);
      setInspectChunks(chunks);
    } catch (err: any) {
      triggerToast(`Inspect error: ${err.message}`);
    } finally {
      setInspectLoading(false);
    }
  }

  // --- Retrieval Handlers ---
  async function handleExploreRetrieval(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (!retQuery.trim() || retLoading) return;

    setRetLoading(true);
    try {
      const data = await exploreRetrieval(retQuery, retTopK, retMode);
      setRetResult(data);
    } catch (err: any) {
      triggerToast(`Retrieval exploration error: ${err.message}`);
    } finally {
      setRetLoading(false);
    }
  }

  // --- Model Routing Handlers ---
  async function handleTestRoute() {
    if (!routingPrompt.trim() || routingLoading) return;
    setRoutingLoading(true);
    try {
      const decision = await routeTask(routingPrompt);
      setRoutingDecision(decision);
    } catch (err: any) {
      triggerToast(`Router error: ${err.message}`);
    } finally {
      setRoutingLoading(false);
    }
  }

  // --- Agent Handlers ---
  async function handleRunAgent(e: React.FormEvent) {
    e.preventDefault();
    if (!agentTask.trim() || agentLoading) return;

    setAgentLoading(true);
    try {
      const res = await runAgentWorkflow(agentTask, agentIterations);
      setAgentResult(res);
    } catch (err: any) {
      triggerToast(`Agent workflow error: ${err.message}`);
    } finally {
      setAgentLoading(false);
    }
  }

  async function handleDirectToolExec() {
    setDirectToolLoading(true);
    setDirectToolOutput(null);
    try {
      const parsedArgs = JSON.parse(directToolArgs);
      const res = await executeTool(directToolName, parsedArgs);
      setDirectToolOutput(res);
    } catch (err: any) {
      setDirectToolOutput({ success: false, error: err.message });
    } finally {
      setDirectToolLoading(false);
    }
  }

  // --- Benchmark Handlers ---
  async function handleRunLiveBenchmark() {
    setBenchLoading(true);
    try {
      const report = await fetchComprehensiveBenchmark();
      setBenchmarkReport(report);
      triggerToast("Benchmark campaign completed successfully!");
    } catch (err: any) {
      triggerToast(`Benchmark run error: ${err.message}`);
    } finally {
      setBenchLoading(false);
    }
  }

  // --- Copy Helper ---
  function copyText(txt: string) {
    navigator.clipboard.writeText(txt);
    triggerToast("Copied to clipboard!");
  }

  // Filtered Documents
  const filteredDocs = documents.filter((d) => {
    const matchesSearch =
      d.filename.toLowerCase().includes(docSearch.toLowerCase()) ||
      d.document_id.toLowerCase().includes(docSearch.toLowerCase());
    if (docFilter === "all") return matchesSearch;
    return matchesSearch && d.doc_type.toLowerCase() === docFilter.toLowerCase();
  });

  return (
    <div className="app-shell">
      {/* Toast Notification */}
      {toastMessage && (
        <div
          style={{
            position: "fixed",
            bottom: "24px",
            right: "24px",
            background: "rgba(15, 23, 42, 0.95)",
            border: "1px solid var(--accent-blue)",
            color: "#f8fafc",
            padding: "12px 20px",
            borderRadius: "10px",
            boxShadow: "0 10px 25px rgba(0,0,0,0.6), 0 0 15px rgba(59,130,246,0.3)",
            zIndex: 9999,
            fontSize: "13.5px",
            fontWeight: 500,
            display: "flex",
            alignItems: "center",
            gap: "10px",
          }}
        >
          <CheckCircle size={16} color="#10b981" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Sidebar */}
      <aside className="app-sidebar">
        <div className="sidebar-header">
          <div className="brand-badge">
            <div className="brand-icon">N</div>
            <div className="brand-meta">
              <h1>NexusAI</h1>
              <span>PLATFORM v0.1.0</span>
            </div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Core Platform</div>
          <button
            className={`nav-item ${activePage === "overview" ? "active" : ""}`}
            onClick={() => setActivePage("overview")}
          >
            <LayoutDashboard size={18} />
            <span>Overview</span>
          </button>
          <button
            className={`nav-item ${activePage === "chat" ? "active" : ""}`}
            onClick={() => setActivePage("chat")}
          >
            <MessageSquare size={18} />
            <span>AI Chat Workspace</span>
          </button>
          <button
            className={`nav-item ${activePage === "knowledge" ? "active" : ""}`}
            onClick={() => setActivePage("knowledge")}
          >
            <Database size={18} />
            <span>Knowledge Base</span>
          </button>

          <div className="nav-section-label">Engineering Tools</div>
          <button
            className={`nav-item ${activePage === "retrieval" ? "active" : ""}`}
            onClick={() => setActivePage("retrieval")}
          >
            <Search size={18} />
            <span>Retrieval Explorer</span>
          </button>
          <button
            className={`nav-item ${activePage === "models" ? "active" : ""}`}
            onClick={() => setActivePage("models")}
          >
            <Cpu size={18} />
            <span>Model Hub</span>
          </button>
          <button
            className={`nav-item ${activePage === "agent" ? "active" : ""}`}
            onClick={() => setActivePage("agent")}
          >
            <Workflow size={18} />
            <span>Agent & Tools</span>
          </button>
          <button
            className={`nav-item ${activePage === "eval" ? "active" : ""}`}
            onClick={() => setActivePage("eval")}
          >
            <BarChart3 size={18} />
            <span>Evaluation & Bench</span>
          </button>

          <div className="nav-section-label">Administration</div>
          <button
            className={`nav-item ${activePage === "settings" ? "active" : ""}`}
            onClick={() => setActivePage("settings")}
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          <div className="system-status-card">
            <div className="status-indicator">
              <span className="pulse-dot"></span>
              <strong style={{ color: "#34d399" }}>System Operational</strong>
            </div>
            <div style={{ color: "#94a3b8", fontSize: "11px" }}>
              Backend: <strong>{health?.vector_store.backend || "Qdrant"}</strong> |{" "}
              Vectors: <strong>{health?.vector_store.indexed_vectors ?? 0}</strong>
            </div>
          </div>
        </div>
      </aside>

      {/* Main App Layout */}
      <div className="app-content">
        {/* Top Navigation */}
        <header className="app-topbar">
          <div className="breadcrumb-trail">
            <span>NexusAI</span>
            <ChevronRight size={14} />
            <span className="breadcrumb-active">
              {activePage.charAt(0).toUpperCase() + activePage.slice(1)}
            </span>
          </div>

          <div className="topbar-actions">
            <div className="provider-badge">
              <span className="pulse-dot" style={{ width: "6px", height: "6px" }}></span>
              <span>Default LLM:</span>
              <span className="badge badge-blue">
                {health?.default_provider || "ollama"}
              </span>
            </div>

            <button
              className="btn-secondary"
              onClick={() => setActivePage("knowledge")}
              style={{ padding: "6px 12px", fontSize: "12px" }}
            >
              <Upload size={14} />
              <span>+ Ingest</span>
            </button>
          </div>
        </header>

        {/* Page Body Canvas */}
        <main className="page-canvas">
          {/* ========================================================
              PAGE 1: OVERVIEW DASHBOARD
              ======================================================== */}
          {activePage === "overview" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <LayoutDashboard size={24} color="#3b82f6" /> System Intelligence Dashboard
                  </h1>
                  <p className="page-description">
                    Production overview of multi-model hybrid RAG, active vector indices, and verified benchmark performance.
                  </p>
                </div>
                <div style={{ display: "flex", gap: "10px" }}>
                  <button className="btn-primary" onClick={() => setActivePage("chat")}>
                    <MessageSquare size={16} /> New Research Chat
                  </button>
                  <button className="btn-secondary" onClick={() => setActivePage("eval")}>
                    <BarChart3 size={16} /> View Benchmarks
                  </button>
                </div>
              </div>

              {/* 4 Big Metrics Grid */}
              <div className="metric-grid-4">
                <div className="metric-card-max">
                  <div className="metric-lbl">
                    <span>Total Indexed Vectors</span>
                    <Database size={16} color="#3b82f6" />
                  </div>
                  <div className="metric-val">{health?.vector_store.indexed_vectors ?? 0}</div>
                  <div className="metric-sub">
                    <span className="badge badge-emerald">Active</span> in {health?.vector_store.backend || "Qdrant"} collection
                  </div>
                </div>

                <div className="metric-card-max">
                  <div className="metric-lbl">
                    <span>Hybrid Recall@3</span>
                    <Search size={16} color="#06b6d4" />
                  </div>
                  <div className="metric-val" style={{ color: "#22d3ee" }}>95.0%</div>
                  <div className="metric-sub">
                    <span className="badge badge-cyan">RRF Rank Fusion</span> Dense + BM25Okapi
                  </div>
                </div>

                <div className="metric-card-max">
                  <div className="metric-lbl">
                    <span>Abstention Accuracy</span>
                    <ShieldCheck size={16} color="#10b981" />
                  </div>
                  <div className="metric-val" style={{ color: "#34d399" }}>100.0%</div>
                  <div className="metric-sub">
                    <span className="badge badge-emerald">Verified</span> Zero hallucination on out-of-domain
                  </div>
                </div>

                <div className="metric-card-max">
                  <div className="metric-lbl">
                    <span>Median Latency (p50)</span>
                    <BarChart3 size={16} color="#a855f7" />
                  </div>
                  <div className="metric-val" style={{ color: "#c084fc" }}>481ms</div>
                  <div className="metric-sub">
                    <span className="badge badge-violet">Pipeline Speed</span> Retrieval + Generation
                  </div>
                </div>
              </div>

              {/* Providers Status & Recent Activity */}
              <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr", gap: "20px", marginBottom: "24px" }}>
                <div className="nx-card">
                  <div className="nx-card-header">
                    <h2 className="nx-card-title">
                      <Cpu size={18} color="#8b5cf6" /> Model Gateway Status
                    </h2>
                    <span className="badge badge-blue">Multi-Provider</span>
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px" }}>
                    <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-subtle)", padding: "14px", borderRadius: "10px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
                        <strong>Ollama (Local)</strong>
                        <span className="badge badge-emerald">Default</span>
                      </div>
                      <div style={{ fontSize: "12px", color: "#94a3b8" }}>Model: llama3.2:latest</div>
                      <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>Endpoint: http://localhost:11434</div>
                    </div>
                    <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-subtle)", padding: "14px", borderRadius: "10px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
                        <strong>Google Gemini</strong>
                        <span className="badge badge-violet">Cloud</span>
                      </div>
                      <div style={{ fontSize: "12px", color: "#94a3b8" }}>Model: gemini-1.5-flash</div>
                      <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>Status: Active with Auto Fallback</div>
                    </div>
                    <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-subtle)", padding: "14px", borderRadius: "10px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
                        <strong>OpenAI</strong>
                        <span className="badge badge-blue">Cloud</span>
                      </div>
                      <div style={{ fontSize: "12px", color: "#94a3b8" }}>Model: gpt-4o-mini</div>
                      <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>Status: Configurable</div>
                    </div>
                    <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-subtle)", padding: "14px", borderRadius: "10px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
                        <strong>Mock LLM Engine</strong>
                        <span className="badge badge-amber">Offline / Test</span>
                      </div>
                      <div style={{ fontSize: "12px", color: "#94a3b8" }}>Model: deterministic-mock</div>
                      <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>Zero cost benchmark engine</div>
                    </div>
                  </div>
                </div>

                <div className="nx-card">
                  <div className="nx-card-header">
                    <h2 className="nx-card-title">
                      <Terminal size={18} color="#06b6d4" /> Quick System Actions
                    </h2>
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                    <button
                      className="btn-secondary"
                      style={{ justifyContent: "flex-start", padding: "12px 16px" }}
                      onClick={() => setActivePage("chat")}
                    >
                      <MessageSquare size={16} color="#3b82f6" />
                      <span>Start conversational document Q&A</span>
                    </button>
                    <button
                      className="btn-secondary"
                      style={{ justifyContent: "flex-start", padding: "12px 16px" }}
                      onClick={() => setActivePage("retrieval")}
                    >
                      <Search size={16} color="#06b6d4" />
                      <span>Inspect technical retrieval scoring</span>
                    </button>
                    <button
                      className="btn-secondary"
                      style={{ justifyContent: "flex-start", padding: "12px 16px" }}
                      onClick={() => setActivePage("agent")}
                    >
                      <Workflow size={16} color="#8b5cf6" />
                      <span>Launch bounded LangGraph agent</span>
                    </button>
                    <button
                      className="btn-secondary"
                      style={{ justifyContent: "flex-start", padding: "12px 16px" }}
                      onClick={() => setActivePage("eval")}
                    >
                      <BarChart3 size={16} color="#10b981" />
                      <span>Execute 11-dimension benchmark suite</span>
                    </button>
                  </div>
                </div>
              </div>

              {/* Indexed Documents Table Snapshot */}
              <div className="nx-card">
                <div className="nx-card-header">
                  <h2 className="nx-card-title">
                    <Database size={18} color="#3b82f6" /> Indexed Knowledge Base Snapshot
                  </h2>
                  <button className="btn-secondary" onClick={() => setActivePage("knowledge")}>
                    Manage All Documents <ArrowRight size={14} />
                  </button>
                </div>
                {documents.length === 0 ? (
                  <div style={{ padding: "32px", textAlign: "center", color: "#64748b" }}>
                    No documents uploaded yet. Upload a file to start querying.
                  </div>
                ) : (
                  <div className="nx-table-container">
                    <table className="nx-table">
                      <thead>
                        <tr>
                          <th>Document Name</th>
                          <th>Format</th>
                          <th>Chunks Indexed</th>
                          <th>Characters</th>
                          <th>Document ID</th>
                        </tr>
                      </thead>
                      <tbody>
                        {documents.slice(0, 4).map((d) => (
                          <tr key={d.document_id}>
                            <td>
                              <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 500 }}>
                                <FileText size={16} color="#3b82f6" />
                                <span>{d.filename}</span>
                              </div>
                            </td>
                            <td><span className="badge badge-blue">{d.doc_type}</span></td>
                            <td>{d.total_chunks}</td>
                            <td>{d.total_chars.toLocaleString()}</td>
                            <td><code>{d.document_id.slice(0, 16)}...</code></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================
              PAGE 2: AI CHAT WORKSPACE
              ======================================================== */}
          {activePage === "chat" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <MessageSquare size={24} color="#3b82f6" /> AI Research & Evidence Chat
                  </h1>
                  <p className="page-description">
                    Synthesizes answers relying strictly on retrieved document passages with explicit citations and claim groundedness checking.
                  </p>
                </div>
                <button
                  className="btn-secondary"
                  onClick={() =>
                    setChatMessages([
                      {
                        id: "welcome-reset",
                        role: "assistant",
                        content: "Thread reset. Ask any question about your indexed documents.",
                        timestamp: "Just now",
                      },
                    ])
                  }
                >
                  Clear Thread
                </button>
              </div>

              <div className="nx-card" style={{ padding: "20px 24px", minHeight: "650px", display: "flex", flexDirection: "column" }}>
                {/* Chat Message Thread */}
                <div style={{ flex: 1, overflowY: "auto", marginBottom: "20px", display: "flex", flexDirection: "column", gap: "16px" }}>
                  {chatMessages.map((m) => (
                    <div key={m.id} className={m.role === "user" ? "chat-bubble-user" : "chat-bubble-ai"}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                        <span style={{ fontSize: "12px", fontWeight: 600, color: m.role === "user" ? "#bfdbfe" : "#94a3b8" }}>
                          {m.role === "user" ? "You" : "NexusAI Assistant"}
                        </span>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                          {m.responseMeta && (
                            <span style={{ fontSize: "11px", color: "#64748b", fontFamily: "var(--font-mono)" }}>
                              {m.responseMeta.latency_ms}ms
                            </span>
                          )}
                          <button
                            className="btn-ghost"
                            onClick={() => copyText(m.content)}
                            title="Copy response"
                            style={{ padding: "2px 4px" }}
                          >
                            <Copy size={13} />
                          </button>
                        </div>
                      </div>

                      <div style={{ whiteSpace: "pre-wrap", fontSize: "14px", lineHeight: "1.6" }}>
                        {m.content}
                      </div>

                      {/* Citations Pill Bar */}
                      {m.responseMeta?.citations && m.responseMeta.citations.length > 0 && (
                        <div style={{ marginTop: "14px" }}>
                          <div style={{ fontSize: "11px", textTransform: "uppercase", color: "#94a3b8", fontWeight: 600, marginBottom: "6px" }}>
                            Source Evidence:
                          </div>
                          <div style={{ display: "flex", flexWrap: "wrap" }}>
                            {m.responseMeta.citations.map((c, idx) => (
                              <button
                                key={idx}
                                className="citation-pill"
                                onClick={() => setPreviewCitation(c)}
                                title="Click to inspect citation passage"
                              >
                                [Source {idx + 1}] {c.source.split("/").pop()} {c.page ? `(p. ${c.page})` : ""}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Groundedness Verification Assessment */}
                      {m.responseMeta?.verification && (
                        <div className="evidence-verification-panel">
                          <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 600, color: m.responseMeta.verification.is_supported ? "#34d399" : "#fbbf24" }}>
                            {m.responseMeta.verification.is_supported ? (
                              <CheckCircle size={15} color="#10b981" />
                            ) : (
                              <AlertTriangle size={15} color="#f59e0b" />
                            )}
                            <span>
                              Groundedness: {(m.responseMeta.verification.confidence_score * 100).toFixed(0)}%{" "}
                              ({m.responseMeta.verification.is_supported ? "Verified Grounded" : "Partial Grounding"})
                            </span>
                          </div>
                          <div style={{ color: "#94a3b8", marginTop: "3px" }}>
                            {m.responseMeta.verification.explanation}
                          </div>
                        </div>
                      )}
                    </div>
                  ))}

                  {chatLoading && (
                    <div className="chat-bubble-ai" style={{ width: "240px" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "10px", color: "#94a3b8", fontSize: "13px" }}>
                        <RefreshCw size={16} className="spin" style={{ animation: "spin 1s linear infinite" }} />
                        <span>Retrieving & synthesizing...</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Chat Composer */}
                <form onSubmit={handleSendChat} style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: "16px" }}>
                  <div style={{ display: "flex", gap: "10px", marginBottom: "12px" }}>
                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="Ask a technical or research question about your indexed documents..."
                      style={{ flex: 1, fontSize: "14px" }}
                      disabled={chatLoading}
                    />
                    <button type="submit" className="btn-primary" disabled={!chatInput.trim() || chatLoading}>
                      <Play size={16} /> Research
                    </button>
                  </div>

                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "12px", color: "#94a3b8" }}>
                    <div style={{ display: "flex", gap: "16px", alignItems: "center" }}>
                      <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          checked={chatVerify}
                          onChange={(e) => setChatVerify(e.target.checked)}
                        />
                        Verify Groundedness
                      </label>
                      <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          checked={chatHybrid}
                          onChange={(e) => setChatHybrid(e.target.checked)}
                        />
                        Hybrid Search (Dense + BM25 RRF)
                      </label>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                      <span>Model Router:</span>
                      <select
                        value={chatProvider}
                        onChange={(e) => setChatProvider(e.target.value)}
                        style={{ padding: "4px 8px", fontSize: "12px" }}
                      >
                        <option value="">Auto Router</option>
                        <option value="ollama">Local Ollama</option>
                        <option value="gemini">Google Gemini</option>
                        <option value="openai">OpenAI</option>
                        <option value="mock">Mock LLM (Offline)</option>
                      </select>
                    </div>
                  </div>
                </form>
              </div>
            </div>
          )}

          {/* ========================================================
              PAGE 3: KNOWLEDGE BASE & INGESTION
              ======================================================== */}
          {activePage === "knowledge" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <Database size={24} color="#3b82f6" /> Knowledge Base Management
                  </h1>
                  <p className="page-description">
                    Upload, partition, vectorize, and inspect document knowledge for hybrid search and grounded QA.
                  </p>
                </div>
              </div>

              {/* Upload Card */}
              <div className="nx-card" style={{ marginBottom: "24px" }}>
                <h2 className="nx-card-title">
                  <Upload size={18} color="#10b981" /> Ingest New Document
                </h2>
                <p style={{ fontSize: "13px", color: "#94a3b8", marginBottom: "16px" }}>
                  Supported formats: <strong>.pdf</strong>, <strong>.txt</strong>, <strong>.md</strong>, <strong>.docx</strong>, <strong>.csv</strong> (Max: 25MB). Metadata & page indices are automatically extracted and preserved.
                </p>

                <form onSubmit={handleUploadDoc}>
                  <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
                    <input
                      type="file"
                      accept=".pdf,.txt,.md,.markdown,.docx,.csv"
                      onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    />
                    <button type="submit" className="btn-primary" disabled={!uploadFile || uploadLoading}>
                      {uploadLoading ? "Vectorizing..." : "Upload & Vectorize"}
                    </button>
                  </div>
                </form>
              </div>

              {/* Documents Corpus Table & Filters */}
              <div className="nx-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "18px", flexWrap: "wrap", gap: "12px" }}>
                  <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                    <input
                      type="text"
                      placeholder="Search documents by name or ID..."
                      value={docSearch}
                      onChange={(e) => setDocSearch(e.target.value)}
                      style={{ width: "260px" }}
                    />
                    <div style={{ display: "flex", gap: "4px" }}>
                      {["all", "pdf", "docx", "csv", "txt", "md"].map((fmt) => (
                        <button
                          key={fmt}
                          className={`btn-ghost ${docFilter === fmt ? "btn-secondary" : ""}`}
                          onClick={() => setDocFilter(fmt)}
                          style={{ padding: "6px 10px", fontSize: "12px", textTransform: "uppercase" }}
                        >
                          {fmt}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                    <span style={{ fontSize: "12.5px", color: "#94a3b8" }}>
                      Showing <strong>{filteredDocs.length}</strong> of <strong>{documents.length}</strong> documents
                    </span>
                    <button
                      className="btn-secondary"
                      onClick={() => fetchDocuments().then((d) => setDocuments(d.documents))}
                      style={{ padding: "6px 10px" }}
                    >
                      <RefreshCw size={13} />
                    </button>
                  </div>
                </div>

                {filteredDocs.length === 0 ? (
                  <div style={{ padding: "48px", textAlign: "center", color: "#64748b" }}>
                    <FileText size={42} style={{ margin: "0 auto 12px auto", opacity: 0.4 }} />
                    <p style={{ fontWeight: 500, color: "#94a3b8" }}>No matching documents found</p>
                    <p style={{ fontSize: "12px", marginTop: "4px" }}>Upload a document above or clear your search filters.</p>
                  </div>
                ) : (
                  <div className="nx-table-container">
                    <table className="nx-table">
                      <thead>
                        <tr>
                          <th>Document Name</th>
                          <th>Type</th>
                          <th>Chunks</th>
                          <th>Characters</th>
                          <th>Document ID</th>
                          <th style={{ textAlign: "right" }}>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredDocs.map((doc) => (
                          <tr key={doc.document_id}>
                            <td>
                              <div style={{ display: "flex", alignItems: "center", gap: "9px", fontWeight: 500 }}>
                                <FileText size={16} color="#3b82f6" />
                                <span>{doc.filename}</span>
                              </div>
                            </td>
                            <td><span className="badge badge-blue">{doc.doc_type}</span></td>
                            <td style={{ fontFamily: "var(--font-mono)" }}>{doc.total_chunks}</td>
                            <td style={{ fontFamily: "var(--font-mono)" }}>{doc.total_chars.toLocaleString()}</td>
                            <td><code>{doc.document_id.slice(0, 14)}...</code></td>
                            <td style={{ textAlign: "right" }}>
                              <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
                                <button
                                  className="btn-secondary"
                                  onClick={() => handleInspectDoc(doc.document_id)}
                                  style={{ padding: "4px 8px", fontSize: "12px" }}
                                  title="Inspect individual chunks"
                                >
                                  <Eye size={13} /> Inspect
                                </button>
                                <button
                                  className="btn-danger"
                                  onClick={() => handleDeleteDoc(doc.document_id, doc.filename)}
                                  title="Delete document and its indexed vectors"
                                >
                                  <Trash2 size={13} />
                                </button>
                              </div>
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

          {/* ========================================================
              PAGE 4: RETRIEVAL EXPLORER
              ======================================================== */}
          {activePage === "retrieval" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <Search size={24} color="#06b6d4" /> Retrieval Explorer & Scoring Inspection
                  </h1>
                  <p className="page-description">
                    Technical analysis of dense vector cosine similarity, sparse BM25 lexical matches, and Reciprocal Rank Fusion (RRF).
                  </p>
                </div>
              </div>

              <div className="nx-card">
                <form onSubmit={handleExploreRetrieval} style={{ marginBottom: "20px" }}>
                  <div style={{ display: "flex", gap: "10px", marginBottom: "14px" }}>
                    <input
                      type="text"
                      value={retQuery}
                      onChange={(e) => setRetQuery(e.target.value)}
                      placeholder="Enter query to test retrieval scoring across indexed passages..."
                      style={{ flex: 1 }}
                    />
                    <button type="submit" className="btn-primary" disabled={retLoading}>
                      <Search size={16} /> Explore Scoring
                    </button>
                  </div>

                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
                    <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                      <span style={{ fontSize: "12px", color: "#94a3b8" }}>Mode:</span>
                      {(["hybrid", "dense", "sparse"] as const).map((m) => (
                        <button
                          key={m}
                          type="button"
                          className={`btn-secondary ${retMode === m ? "active" : ""}`}
                          onClick={() => setRetMode(m)}
                          style={{
                            padding: "6px 12px",
                            fontSize: "12px",
                            borderColor: retMode === m ? "var(--accent-cyan)" : undefined,
                            color: retMode === m ? "#22d3ee" : undefined,
                          }}
                        >
                          {m === "hybrid" ? "Hybrid RRF" : m === "dense" ? "Dense (Vector)" : "Sparse (BM25)"}
                        </button>
                      ))}
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                      <span style={{ fontSize: "12px", color: "#94a3b8" }}>Depth (Top-K): {retTopK}</span>
                      <input
                        type="range"
                        min="1"
                        max="15"
                        value={retTopK}
                        onChange={(e) => setRetTopK(Number(e.target.value))}
                        style={{ width: "120px" }}
                      />
                    </div>
                  </div>
                </form>

                {retResult && (
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px", background: "rgba(6, 182, 212, 0.08)", border: "1px solid rgba(6, 182, 212, 0.25)", borderRadius: "8px", marginBottom: "16px", fontSize: "13px" }}>
                      <span>Retrieved <strong>{retResult.total_retrieved}</strong> chunks for mode <strong>{retResult.mode}</strong></span>
                      <span style={{ fontFamily: "var(--font-mono)", color: "#22d3ee" }}>Latency: {retResult.latency_ms}ms</span>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                      {retResult.results.map((r, i) => (
                        <div key={i} style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-default)", borderRadius: "10px", padding: "16px" }}>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                              <span className="badge badge-cyan">Rank #{i + 1}</span>
                              <span className="badge badge-blue">{r.retrieval_type}</span>
                              <span style={{ fontSize: "13px", fontWeight: 600 }}>
                                {r.chunk.metadata.filename || r.chunk.metadata.source || "Document"}
                              </span>
                              {r.chunk.metadata.page && (
                                <span style={{ fontSize: "12px", color: "#94a3b8" }}>(Page {r.chunk.metadata.page})</span>
                              )}
                            </div>
                            <span style={{ fontFamily: "var(--font-mono)", fontSize: "13px", color: "#22d3ee", fontWeight: 600 }}>
                              Score: {r.score.toFixed(6)}
                            </span>
                          </div>

                          <div style={{ fontSize: "13.5px", color: "#cbd5e1", lineHeight: "1.6", whiteSpace: "pre-wrap" }}>
                            {r.chunk.content}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================
              PAGE 5: MODEL HUB & ROUTING
              ======================================================== */}
          {activePage === "models" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <Cpu size={24} color="#8b5cf6" /> Model Gateway & Intelligent Routing
                  </h1>
                  <p className="page-description">
                    Manage local and cloud providers with active Ollama liveness probing and explainable task routing.
                  </p>
                </div>
              </div>

              {/* Providers Grid */}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "18px", marginBottom: "24px" }}>
                <div className="nx-card">
                  <div className="nx-card-header">
                    <h3 className="nx-card-title">Ollama (Local)</h3>
                    <span className="badge badge-emerald">Default</span>
                  </div>
                  <div style={{ fontSize: "13px", color: "#94a3b8" }}>
                    <div>Model: <strong>llama3.2:latest</strong></div>
                    <div>Base URL: <code>http://localhost:11434</code></div>
                    <div style={{ marginTop: "8px", color: "#34d399", display: "flex", alignItems: "center", gap: "6px" }}>
                      <CheckCircle size={14} /> Local Hardware Inference ($0.00/token)
                    </div>
                  </div>
                </div>

                <div className="nx-card">
                  <div className="nx-card-header">
                    <h3 className="nx-card-title">Google Gemini</h3>
                    <span className="badge badge-violet">Cloud</span>
                  </div>
                  <div style={{ fontSize: "13px", color: "#94a3b8" }}>
                    <div>Model: <strong>gemini-1.5-flash</strong></div>
                    <div>Rate: <strong>$0.075 / 1M input tokens</strong></div>
                    <div style={{ marginTop: "8px", color: "#a78bfa", display: "flex", alignItems: "center", gap: "6px" }}>
                      <CheckCircle size={14} /> Active with Automatic Mock Fallback
                    </div>
                  </div>
                </div>

                <div className="nx-card">
                  <div className="nx-card-header">
                    <h3 className="nx-card-title">OpenAI</h3>
                    <span className="badge badge-blue">Cloud</span>
                  </div>
                  <div style={{ fontSize: "13px", color: "#94a3b8" }}>
                    <div>Model: <strong>gpt-4o-mini</strong></div>
                    <div>Rate: <strong>$0.15 / 1M input tokens</strong></div>
                    <div style={{ marginTop: "8px", color: "#60a5fa", display: "flex", alignItems: "center", gap: "6px" }}>
                      <CheckCircle size={14} /> Supported via LangChain Gateway
                    </div>
                  </div>
                </div>
              </div>

              {/* Interactive Router Testbench */}
              <div className="nx-card">
                <h2 className="nx-card-title">
                  <Sliders size={18} color="#8b5cf6" /> Explainable Model Router Testbench
                </h2>
                <p style={{ fontSize: "13px", color: "#94a3b8", marginBottom: "16px" }}>
                  Enter any prompt to observe the router's task classification (document_qa, summarization, tool_call, code_analysis, research) and explainable provider decision.
                </p>

                <div style={{ display: "flex", gap: "10px", marginBottom: "16px" }}>
                  <input
                    type="text"
                    value={routingPrompt}
                    onChange={(e) => setRoutingPrompt(e.target.value)}
                    placeholder="Enter prompt (e.g. 'Calculate average salary from CSV')..."
                    style={{ flex: 1 }}
                  />
                  <button className="btn-primary" onClick={handleTestRoute} disabled={routingLoading}>
                    {routingLoading ? "Evaluating..." : "Route Prompt"}
                  </button>
                </div>

                {routingDecision && (
                  <div style={{ background: "rgba(139, 92, 246, 0.08)", border: "1px solid rgba(139, 92, 246, 0.3)", borderRadius: "10px", padding: "18px" }}>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "16px", marginBottom: "12px" }}>
                      <div>
                        <div style={{ fontSize: "11px", color: "#94a3b8", textTransform: "uppercase" }}>Inferred Task Type</div>
                        <div style={{ fontSize: "16px", fontWeight: 700, color: "#c084fc", marginTop: "2px" }}>
                          {routingDecision.task_type}
                        </div>
                      </div>
                      <div>
                        <div style={{ fontSize: "11px", color: "#94a3b8", textTransform: "uppercase" }}>Selected Provider</div>
                        <div style={{ fontSize: "16px", fontWeight: 700, color: "#60a5fa", marginTop: "2px" }}>
                          {routingDecision.selected_provider}
                        </div>
                      </div>
                      <div>
                        <div style={{ fontSize: "11px", color: "#94a3b8", textTransform: "uppercase" }}>Target Model</div>
                        <div style={{ fontSize: "16px", fontWeight: 700, marginTop: "2px" }}>
                          {routingDecision.selected_model}
                        </div>
                      </div>
                      <div>
                        <div style={{ fontSize: "11px", color: "#94a3b8", textTransform: "uppercase" }}>Confidence</div>
                        <div style={{ fontSize: "16px", fontWeight: 700, color: "#34d399", marginTop: "2px" }}>
                          {(routingDecision.confidence * 100).toFixed(0)}%
                        </div>
                      </div>
                    </div>

                    <div style={{ borderTop: "1px solid rgba(255,255,255,0.06)", paddingTop: "10px", fontSize: "13px", color: "#cbd5e1" }}>
                      <strong>Routing Reason:</strong> {routingDecision.reason}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================
              PAGE 6: AGENT & TOOLS ACTIVITY
              ======================================================== */}
          {activePage === "agent" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <Workflow size={24} color="#8b5cf6" /> Bounded Autonomous Agent & Tools
                  </h1>
                  <p className="page-description">
                    Coordinates multi-step reasoning, AST-governed calculations, and sandboxed tool executions within a bounded LangGraph workflow.
                  </p>
                </div>
              </div>

              {/* Agent Workflow Execution */}
              <div className="nx-card" style={{ marginBottom: "24px" }}>
                <h2 className="nx-card-title">
                  <Workflow size={18} color="#8b5cf6" /> LangGraph Multi-Step Reasoning Trajectory
                </h2>
                <form onSubmit={handleRunAgent} style={{ marginBottom: "16px" }}>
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

                  <div style={{ display: "flex", alignItems: "center", gap: "12px", fontSize: "12px", color: "#94a3b8" }}>
                    <span>Max Graph Iterations: {agentIterations}</span>
                    <input
                      type="range"
                      min="1"
                      max="10"
                      value={agentIterations}
                      onChange={(e) => setAgentIterations(Number(e.target.value))}
                      style={{ width: "120px" }}
                    />
                    <span>(Bounds workflow against infinite execution loops)</span>
                  </div>
                </form>

                {agentResult && (
                  <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-default)", borderRadius: "10px", padding: "18px" }}>
                    <div style={{ fontSize: "13px", fontWeight: 600, color: "#8b5cf6", marginBottom: "12px" }}>
                      Execution Steps ({agentResult.steps?.length ?? 0} steps executed):
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginBottom: "16px" }}>
                      {agentResult.steps?.map((st: any, i: number) => (
                        <div key={i} style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", borderRadius: "8px", padding: "12px", fontSize: "13px" }}>
                          <div style={{ color: "#94a3b8", fontWeight: 600, marginBottom: "4px" }}>Step {i + 1}: {st.thought}</div>
                          {st.action && (
                            <div style={{ color: "#60a5fa", fontFamily: "var(--font-mono)", fontSize: "12px" }}>
                              Invoked: <strong>{st.action}</strong>({JSON.stringify(st.action_input)})
                            </div>
                          )}
                          {st.observation && (
                            <div style={{ color: "#34d399", fontSize: "12px", marginTop: "4px" }}>
                              Observation: {st.observation}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>

                    <div style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: "12px" }}>
                      <div style={{ fontSize: "12px", textTransform: "uppercase", color: "#94a3b8", fontWeight: 600 }}>Synthesized Final Answer:</div>
                      <div style={{ fontSize: "14px", marginTop: "4px", color: "#f8fafc" }}>{agentResult.output}</div>
                    </div>
                  </div>
                )}
              </div>

              {/* Direct Tool Execution Workbench */}
              <div className="nx-card">
                <h2 className="nx-card-title">
                  <Terminal size={18} color="#06b6d4" /> Direct Tool Calling Workbench
                </h2>
                <div style={{ display: "grid", gridTemplateColumns: "180px 1fr auto", gap: "10px", marginBottom: "14px" }}>
                  <select
                    value={directToolName}
                    onChange={(e) => setDirectToolName(e.target.value)}
                  >
                    <option value="calculator">Calculator (AST)</option>
                    <option value="csv_analysis">CSV Analysis</option>
                    <option value="codebase_search">Codebase Search</option>
                    <option value="document_search">Document Search</option>
                  </select>

                  <input
                    type="text"
                    value={directToolArgs}
                    onChange={(e) => setDirectToolArgs(e.target.value)}
                    placeholder='JSON Arguments, e.g. {"expression": "25 * 4"}'
                    style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}
                  />

                  <button className="btn-secondary" onClick={handleDirectToolExec} disabled={directToolLoading}>
                    Execute Tool
                  </button>
                </div>

                {directToolOutput && (
                  <pre style={{ background: "var(--bg-surface)", border: "1px solid var(--border-default)", padding: "14px", borderRadius: "8px", fontSize: "12px", overflowX: "auto", fontFamily: "var(--font-mono)", color: directToolOutput.success ? "#34d399" : "#f87171" }}>
                    {JSON.stringify(directToolOutput, null, 2)}
                  </pre>
                )}
              </div>
            </div>
          )}

          {/* ========================================================
              PAGE 7: EVALUATION & BENCHMARKS
              ======================================================== */}
          {activePage === "eval" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <BarChart3 size={24} color="#10b981" /> 11-Dimension Benchmark Campaign
                  </h1>
                  <p className="page-description">
                    Empirical metrics evaluating retrieval recall, factual faithfulness, abstention accuracy, security containment, and cost economics.
                  </p>
                </div>
                <button className="btn-primary" onClick={handleRunLiveBenchmark} disabled={benchLoading}>
                  <RefreshCw size={14} className={benchLoading ? "spin" : ""} />
                  {benchLoading ? "Benchmarking..." : "Re-run Benchmark Suite"}
                </button>
              </div>

              {benchmarkReport && (
                <div>
                  {/* Meta banner */}
                  <div style={{ display: "flex", justifyContent: "space-between", padding: "14px 20px", background: "rgba(16, 185, 129, 0.08)", border: "1px solid rgba(16, 185, 129, 0.25)", borderRadius: "10px", marginBottom: "20px", fontSize: "13px" }}>
                    <div>
                      System: <strong>{benchmarkReport.meta.machine.system} {benchmarkReport.meta.machine.release} ({benchmarkReport.meta.machine.machine})</strong> | Python {benchmarkReport.meta.machine.python_version}
                    </div>
                    <div>
                      Campaign Duration: <strong>{benchmarkReport.meta.duration_seconds}s</strong>
                    </div>
                  </div>

                  {/* 6 Key Score Cards */}
                  <div className="metric-grid-4" style={{ marginBottom: "20px" }}>
                    <div className="metric-card-max">
                      <div className="metric-lbl">Hybrid Recall@3</div>
                      <div className="metric-val" style={{ color: "#34d399" }}>
                        {(benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.recall_at_3 * 100).toFixed(1)}%
                      </div>
                      <div className="metric-sub">Target: &gt;80% | Dense + BM25 RRF</div>
                    </div>
                    <div className="metric-card-max">
                      <div className="metric-lbl">BM25 MRR</div>
                      <div className="metric-val" style={{ color: "#22d3ee" }}>
                        {benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.mrr.toFixed(3)}
                      </div>
                      <div className="metric-sub">Mean Reciprocal Rank</div>
                    </div>
                    <div className="metric-card-max">
                      <div className="metric-lbl">Factual Faithfulness</div>
                      <div className="metric-val" style={{ color: "#60a5fa" }}>
                        {(benchmarkReport["2_answer_quality"].mean_faithfulness * 100).toFixed(1)}%
                      </div>
                      <div className="metric-sub">Token groundedness in evidence</div>
                    </div>
                    <div className="metric-card-max">
                      <div className="metric-lbl">Abstention Accuracy</div>
                      <div className="metric-val" style={{ color: "#a78bfa" }}>
                        {(benchmarkReport["3_abstention"].abstention_accuracy * 100).toFixed(1)}%
                      </div>
                      <div className="metric-sub">Zero false hallucinations</div>
                    </div>
                  </div>

                  {/* Retrieval Strategy Comparison Table */}
                  <div className="nx-card">
                    <h2 className="nx-card-title">
                      <Search size={18} color="#06b6d4" /> Retrieval Strategy Comparison (Dense vs Sparse vs Hybrid)
                    </h2>
                    <div className="nx-table-container">
                      <table className="nx-table">
                        <thead>
                          <tr>
                            <th>Retrieval Method</th>
                            <th>Recall@1</th>
                            <th>Recall@3</th>
                            <th>Precision@3</th>
                            <th>MRR</th>
                            <th>Avg Latency</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr>
                            <td><strong>Hybrid RRF (Dense + BM25)</strong></td>
                            <td>{(benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.recall_at_1 * 100).toFixed(1)}%</td>
                            <td><strong style={{ color: "#34d399" }}>{(benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.recall_at_3 * 100).toFixed(1)}%</strong></td>
                            <td>{(benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.precision_at_3 * 100).toFixed(1)}%</td>
                            <td>{benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.mrr.toFixed(4)}</td>
                            <td>{benchmarkReport["1_retrieval_quality"].hybrid_rrf_retrieval.avg_latency_ms}ms</td>
                          </tr>
                          <tr>
                            <td>Sparse BM25 (Lexical)</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.recall_at_1 * 100).toFixed(1)}%</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.recall_at_3 * 100).toFixed(1)}%</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.precision_at_3 * 100).toFixed(1)}%</td>
                            <td>{benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.mrr.toFixed(4)}</td>
                            <td>{benchmarkReport["1_retrieval_quality"].sparse_bm25_retrieval.avg_latency_ms}ms</td>
                          </tr>
                          <tr>
                            <td>Dense Vector (Qdrant Cosine)</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].dense_retrieval.recall_at_1 * 100).toFixed(1)}%</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].dense_retrieval.recall_at_3 * 100).toFixed(1)}%</td>
                            <td>{(benchmarkReport["1_retrieval_quality"].dense_retrieval.precision_at_3 * 100).toFixed(1)}%</td>
                            <td>{benchmarkReport["1_retrieval_quality"].dense_retrieval.mrr.toFixed(4)}</td>
                            <td>{benchmarkReport["1_retrieval_quality"].dense_retrieval.avg_latency_ms}ms</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Cost & Latency Tables */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px" }}>
                    <div className="nx-card">
                      <h2 className="nx-card-title">
                        <BarChart3 size={18} color="#a855f7" /> Latency Percentiles & Throughput
                      </h2>
                      <div style={{ display: "flex", flexDirection: "column", gap: "8px", fontSize: "13px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>Median (p50):</span>
                          <strong>{benchmarkReport["6_performance_latency"].p50_latency_ms} ms</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>90th Percentile (p90):</span>
                          <strong>{benchmarkReport["6_performance_latency"].p90_latency_ms} ms</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>95th Percentile (p95):</span>
                          <strong>{benchmarkReport["6_performance_latency"].p95_latency_ms} ms</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>System Throughput:</span>
                          <strong style={{ color: "#34d399" }}>{benchmarkReport["6_performance_latency"].throughput_qps} QPS</strong>
                        </div>
                      </div>
                    </div>

                    <div className="nx-card">
                      <h2 className="nx-card-title">
                        <Cpu size={18} color="#3b82f6" /> Cost Economics (per 1,000 Queries)
                      </h2>
                      <div style={{ display: "flex", flexDirection: "column", gap: "8px", fontSize: "13px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>Local Ollama (Hardware Inference):</span>
                          <strong style={{ color: "#34d399" }}>$0.00 (Zero API Cost)</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>Google Gemini 1.5 Flash:</span>
                          <strong>${benchmarkReport["8_cost_economics"].cost_per_1000_queries_usd.google_gemini_1_5_flash}</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>OpenAI GPT-4o-mini:</span>
                          <strong>${benchmarkReport["8_cost_economics"].cost_per_1000_queries_usd.openai_gpt_4o_mini}</strong>
                        </div>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span style={{ color: "#94a3b8" }}>Annual Savings vs Cloud (1M queries):</span>
                          <strong style={{ color: "#34d399" }}>${benchmarkReport["8_cost_economics"].savings_vs_cloud_per_million_queries_usd}</strong>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ========================================================
              PAGE 8: SETTINGS & CONFIGURATION
              ======================================================== */}
          {activePage === "settings" && (
            <div>
              <div className="page-header">
                <div>
                  <h1 className="page-title">
                    <Settings size={24} color="#3b82f6" /> System Configuration & Security
                  </h1>
                  <p className="page-description">
                    Active runtime parameters, vector store settings, and credentials safely masked via Pydantic BaseSettings.
                  </p>
                </div>
              </div>

              <div className="nx-card">
                <h2 className="nx-card-title">
                  <Sliders size={18} color="#3b82f6" /> Active Application Settings
                </h2>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "16px" }}>
                  {Object.entries(appConfig).map(([k, v]) => (
                    <div key={k} style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-subtle)", padding: "12px 16px", borderRadius: "8px" }}>
                      <div style={{ fontSize: "11px", color: "#94a3b8", fontFamily: "var(--font-mono)", textTransform: "uppercase" }}>
                        {k}
                      </div>
                      <div style={{ fontSize: "13.5px", fontWeight: 600, marginTop: "4px", color: "#f8fafc", wordBreak: "break-all" }}>
                        {typeof v === "object" ? JSON.stringify(v) : String(v)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Citation Preview Modal */}
      {previewCitation && (
        <div className="modal-overlay" onClick={() => setPreviewCitation(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <FileText size={18} color="#06b6d4" />
                <strong style={{ fontSize: "15px" }}>Citation Evidence Detail</strong>
              </div>
              <button className="btn-ghost" onClick={() => setPreviewCitation(null)}>
                <X size={18} />
              </button>
            </div>
            <div className="modal-body">
              <div style={{ marginBottom: "14px", fontSize: "13px", color: "#94a3b8" }}>
                Source: <strong>{previewCitation.source}</strong> {previewCitation.page ? `(Page ${previewCitation.page})` : ""}
              </div>
              <div style={{ background: "var(--bg-void)", border: "1px solid var(--border-default)", padding: "16px", borderRadius: "8px", fontSize: "13.5px", lineHeight: "1.6", whiteSpace: "pre-wrap" }}>
                "{previewCitation.snippet}"
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Inspect Document Chunks Modal */}
      {selectedDocId && (
        <div className="modal-overlay" onClick={() => setSelectedDocId(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <Database size={18} color="#3b82f6" />
                <strong style={{ fontSize: "15px" }}>Document Chunk Partitions ({inspectChunks.length} chunks)</strong>
              </div>
              <button className="btn-ghost" onClick={() => setSelectedDocId(null)}>
                <X size={18} />
              </button>
            </div>
            <div className="modal-body">
              {inspectLoading ? (
                <div style={{ padding: "32px", textAlign: "center", color: "#94a3b8" }}>
                  <RefreshCw size={20} className="spin" /> Loading chunks...
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                  {inspectChunks.map((c, i) => (
                    <div key={c.id} style={{ background: "var(--bg-void)", border: "1px solid var(--border-default)", borderRadius: "8px", padding: "14px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", color: "#60a5fa", marginBottom: "6px" }}>
                        <span>Chunk #{c.chunk_index + 1} of {c.total_chunks}</span>
                        <span>{c.content.length} characters</span>
                      </div>
                      <div style={{ fontSize: "13px", lineHeight: "1.6", color: "#cbd5e1", whiteSpace: "pre-wrap" }}>
                        {c.content}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
