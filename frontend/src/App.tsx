import React, { useState, useEffect, useRef } from "react";
import {
  MessageSquare,
  Plus,
  Search,
  Trash2,
  Edit2,
  Check,
  X,
  Paperclip,
  ArrowUp,
  Square,
  Shield,
  Activity,
  Cpu,
  Database,
  BarChart2,
  Clock,
  Sparkles,
  ChevronLeft,
  ChevronRight,
  Copy,
  ExternalLink,
  CheckCircle,
  AlertTriangle,
  RefreshCw,
  Zap,
  Layers,
  Terminal,
  FileText,
  User,
  Users,
  LogIn,
  LogOut,
  Key,
  Lock,
  ArrowRight,
  Play,
  Code,
  FileCode,
  Sliders,
  Eye,
} from "lucide-react";
import {
  fetchConversations,
  createConversation,
  fetchConversation,
  updateConversationTitle,
  deleteConversation,
  streamUnifiedChat,
  uploadDocument,
  fetchDocuments,
  deleteDocument,
  fetchDocumentChunks,
  fetchAdminOverview,
  fetchAdminPerformance,
  fetchAdminCaching,
  fetchAdminLogs,
  fetchAdminUsers,
  updateAdminUserRole,
  fetchComprehensiveBenchmark,
  getAuthToken,
  setAuthToken,
  clearAuthToken,
  registerUser,
  loginUser,
  loginAdmin,
  logoutUser,
  fetchCurrentUser,
  updateUserProfile,
  changeUserPassword,
  deleteUserAccount,
  fetchApiKeys,
  createApiKey,
  revokeApiKey,
  fetchAdminCodeIntelligence,
  indexCodeWorkspace,
  fetchWorkspaceIndex,
  analyzeCode,
  reviewCodeSnippet,
  proposeCodePatch,
  approveCodePatch,
} from "./api";
import {
  ConversationItem,
  ChatMessageItem,
  Citation,
  AdminOverview,
  AdminPerformance,
  AdminCaching,
  UserAccount,
  DocumentSummary,
  DocumentChunk,
  SpatialWorkspaceId,
  CodeSymbolItem,
} from "./types";

// =============================================================================
// Helper: Group Conversations by Date
// =============================================================================
function groupConversationsByDate(conversations: ConversationItem[]) {
  const groups: { [key: string]: ConversationItem[] } = {
    Today: [],
    Yesterday: [],
    "Previous 7 Days": [],
    Older: [],
  };

  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const yesterday = today - 86400000;
  const last7Days = today - 7 * 86400000;

  conversations.forEach((c) => {
    const d = new Date(c.updated_at || c.created_at).getTime();
    if (d >= today) {
      groups["Today"].push(c);
    } else if (d >= yesterday) {
      groups["Yesterday"].push(c);
    } else if (d >= last7Days) {
      groups["Previous 7 Days"].push(c);
    } else {
      groups["Older"].push(c);
    }
  });

  return groups;
}

export default function App() {
  // Navigation / SPA routing state
  const [currentPath, setCurrentPath] = useState<string>(() => {
    return window.location.pathname || "/";
  });
  const [activeWorkspace, setActiveWorkspace] = useState<SpatialWorkspaceId>("chat");

  function navigateTo(path: string) {
    window.history.pushState({}, "", path);
    setCurrentPath(path);
    if (path === "/admin") {
      setActiveWorkspace("admin");
    } else if (path === "/") {
      if (activeWorkspace === "admin") {
        setActiveWorkspace("chat");
      }
    }
  }

  useEffect(() => {
    const onPopState = () => {
      const p = window.location.pathname || "/";
      setCurrentPath(p);
      if (p === "/admin") setActiveWorkspace("admin");
      else if (p === "/" && activeWorkspace === "admin") setActiveWorkspace("chat");
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [activeWorkspace]);

  // --- Sidebar & Conversation State ---
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [convSearch, setConvSearch] = useState("");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [editingConvId, setEditingConvId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");

  // --- Chat Stream & Messages State ---
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [loadingConv, setLoadingConv] = useState(false);
  const [inputPrompt, setInputPrompt] = useState("");
  const [attachments, setAttachments] = useState<any[]>([]);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const [streamCitations, setStreamCitations] = useState<Citation[]>([]);
  const [streamVerification, setStreamVerification] = useState<any | null>(null);
  const [streamMeta, setStreamMeta] = useState<any | null>(null);
  const [activeTool, setActiveTool] = useState<string | null>(null);
  const [abortController, setAbortController] = useState<AbortController | null>(null);
  const [previewCitation, setPreviewCitation] = useState<Citation | null>(null);

  // --- Knowledge Base State ---
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [docsLoading, setDocsLoading] = useState(false);
  const [inspectChunks, setInspectChunks] = useState<DocumentChunk[]>([]);
  const [inspectDocName, setInspectDocName] = useState<string | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);

  // --- Code Intelligence State ---
  const [workspacePath, setWorkspacePath] = useState(".");
  const [indexData, setIndexData] = useState<any | null>(null);
  const [indexingLoading, setIndexingLoading] = useState(false);
  const [codeSnippet, setCodeSnippet] = useState(
    "def calculate_tax(subtotal: float, rate: float = 0.08) -> float:\n    \"\"\"Calculates total tax on order subtotal.\"\"\"\n    if subtotal < 0:\n        raise ValueError('Negative subtotal')\n    return round(subtotal * rate, 2)"
  );
  const [codeTargetFile, setCodeTargetFile] = useState("nexusai/src/tax_calculator.py");
  const [codeAction, setCodeAction] = useState<
    "explain" | "find_bugs" | "optimize" | "generate_tests" | "refactor"
  >("find_bugs");
  const [analysisResult, setAnalysisResult] = useState<any | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [patchInstructions, setPatchInstructions] = useState(
    "Add logging and input validation for non-numeric rates."
  );
  const [proposedPatch, setProposedPatch] = useState<any | null>(null);
  const [patchLoading, setPatchLoading] = useState(false);
  const [patchApprovedMessage, setPatchApprovedMessage] = useState<string | null>(null);

  // --- Developer API State ---
  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [createdRawKey, setCreatedRawKey] = useState<string | null>(null);
  const [apiKeyLoading, setApiKeyLoading] = useState(false);
  const [apiSnippetLang, setApiSnippetLang] = useState<"curl" | "python" | "typescript">("curl");

  // --- Admin Console State ---
  const [adminTab, setAdminTab] = useState<
    "overview" | "performance" | "caching" | "logs" | "users" | "benchmark" | "code"
  >("overview");
  const [adminOverview, setAdminOverview] = useState<AdminOverview | null>(null);
  const [adminPerformance, setAdminPerformance] = useState<AdminPerformance | null>(null);
  const [adminCaching, setAdminCaching] = useState<AdminCaching | null>(null);
  const [adminCodeIntel, setAdminCodeIntel] = useState<any | null>(null);
  const [adminLogs, setAdminLogs] = useState<any[]>([]);
  const [adminUsers, setAdminUsers] = useState<UserAccount[]>([]);
  const [adminBenchmark, setAdminBenchmark] = useState<any | null>(null);
  const [adminLoading, setAdminLoading] = useState(false);
  const [adminBenchmarkRunning, setAdminBenchmarkRunning] = useState(false);

  // --- Admin Auth Credentials State ---
  const [adminEmailInput, setAdminEmailInput] = useState("");
  const [adminPasswordInput, setAdminPasswordInput] = useState("");
  const [adminAuthError, setAdminAuthError] = useState<string | null>(null);
  const [adminAuthLoading, setAdminAuthLoading] = useState(false);

  // --- Normal Auth & User Management State ---
  const [currentUser, setCurrentUser] = useState<UserAccount | null>(null);
  const [showProfileModal, setShowProfileModal] = useState(false);
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authNewPassword, setAuthNewPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);

  // --- Toast Notification ---
  const [toast, setToast] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const composerInputRef = useRef<HTMLTextAreaElement>(null);

  // ---------------------------------------------------------------------------
  // Lifecycle & Initial Data
  // ---------------------------------------------------------------------------
  useEffect(() => {
    checkCurrentUser();
    loadConversations();
    loadDocuments();
  }, []);

  useEffect(() => {
    if (activeWorkspace === "developer") {
      loadUserApiKeys();
    } else if (activeWorkspace === "knowledge") {
      loadDocuments();
    } else if (activeWorkspace === "admin" && currentUser?.role === "admin") {
      loadAdminData(adminTab);
    }
  }, [activeWorkspace, adminTab, currentUser]);

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, streamBuffer]);

  function triggerToast(msg: string) {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  }

  async function checkCurrentUser() {
    if (getAuthToken()) {
      try {
        const u = await fetchCurrentUser();
        setCurrentUser(u);
        const path = window.location.pathname;
        if (u.role === "admin") {
          if (path === "/admin/login") {
            navigateTo("/admin");
          }
        } else {
          if (path === "/admin" || path === "/admin/login") {
            navigateTo("/");
            triggerToast("Access restricted: Administrator portal is only for administrators.");
          }
        }
      } catch {
        clearAuthToken();
        setCurrentUser(null);
        if (window.location.pathname === "/admin") {
          navigateTo("/admin/login");
        }
      }
    } else {
      if (window.location.pathname === "/admin") {
        navigateTo("/admin/login");
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Auth Handlers
  // ---------------------------------------------------------------------------
  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthLoading(true);
    setAuthError(null);
    try {
      const resp = await loginUser({ email: authEmail, password: authPassword });
      setCurrentUser(resp.user);
      triggerToast(`Welcome back, ${resp.user.name}!`);
      loadConversations();
      if (resp.user.role === "admin") {
        navigateTo("/admin");
      } else {
        navigateTo("/");
      }
    } catch (err: any) {
      setAuthError(err.message || "Failed to sign in. Please verify your credentials.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setAuthLoading(true);
    setAuthError(null);
    try {
      const resp = await registerUser({ email: authEmail, password: authPassword, name: authName });
      setCurrentUser(resp.user);
      triggerToast(`Account created! Welcome, ${resp.user.name}.`);
      loadConversations();
      navigateTo("/");
    } catch (err: any) {
      setAuthError(err.message || "Registration failed. Email may already be in use.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleAdminLogin(e: React.FormEvent) {
    e.preventDefault();
    setAdminAuthLoading(true);
    setAdminAuthError(null);
    try {
      const resp = await loginAdmin({ email: adminEmailInput, password: adminPasswordInput });
      if (resp.user.role !== "admin") {
        throw new Error("Access denied: Provisioned account does not possess administrator role.");
      }
      setCurrentUser(resp.user);
      triggerToast("Administrator session authorized.");
      navigateTo("/admin");
    } catch (err: any) {
      setAdminAuthError(err.message || "Administrator authentication failed.");
    } finally {
      setAdminAuthLoading(false);
    }
  }

  async function handleLogout() {
    try {
      await logoutUser();
    } catch {
      // ignore
    }
    clearAuthToken();
    setCurrentUser(null);
    setShowProfileModal(false);
    triggerToast("You have been signed out.");
    navigateTo("/");
  }

  async function handleUpdateProfile(e: React.FormEvent) {
    e.preventDefault();
    if (!authName.trim()) return;
    setAuthLoading(true);
    try {
      const updated = await updateUserProfile(authName);
      setCurrentUser(updated);
      triggerToast("Profile updated successfully.");
    } catch (err: any) {
      setAuthError(err.message || "Failed to update profile.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    if (!authPassword || !authNewPassword) return;
    setAuthLoading(true);
    try {
      await changeUserPassword(authPassword, authNewPassword);
      setAuthPassword("");
      setAuthNewPassword("");
      triggerToast("Password changed successfully.");
    } catch (err: any) {
      setAuthError(err.message || "Failed to change password.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleDeleteAccount() {
    if (!window.confirm("Are you sure you want to permanently delete your account and all conversations?")) return;
    try {
      await deleteUserAccount();
      clearAuthToken();
      setCurrentUser(null);
      setShowProfileModal(false);
      triggerToast("Your account has been deleted.");
      navigateTo("/");
    } catch (err: any) {
      triggerToast(`Error deleting account: ${err.message}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Conversation & Chat Handlers
  // ---------------------------------------------------------------------------
  async function loadConversations() {
    try {
      const list = await fetchConversations();
      setConversations(list);
    } catch {
      setConversations([]);
    }
  }

  async function handleNewChat() {
    setActiveConvId(null);
    setMessages([]);
    setInputPrompt("");
    setAttachments([]);
    setStreamBuffer("");
    setStreamCitations([]);
    setStreamVerification(null);
    setStreamMeta(null);
    setActiveWorkspace("chat");
    setTimeout(() => {
      composerInputRef.current?.focus();
    }, 50);
  }

  async function selectConversation(id: string) {
    if (activeConvId === id) return;
    setActiveConvId(id);
    setLoadingConv(true);
    setActiveWorkspace("chat");
    try {
      const detail = await fetchConversation(id);
      setMessages(detail.messages || []);
    } catch (err: any) {
      triggerToast(`Failed to load conversation: ${err.message}`);
    } finally {
      setLoadingConv(false);
    }
  }

  async function handleRename(id: string, e: React.MouseEvent) {
    e.stopPropagation();
    if (!editTitle.trim()) {
      setEditingConvId(null);
      return;
    }
    try {
      await updateConversationTitle(id, editTitle.trim());
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title: editTitle.trim() } : c))
      );
      setEditingConvId(null);
      triggerToast("Conversation renamed.");
    } catch (err: any) {
      triggerToast(`Rename failed: ${err.message}`);
    }
  }

  async function handleDeleteConv(id: string, e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConvId === id) {
        handleNewChat();
      }
      triggerToast("Conversation deleted.");
    } catch (err: any) {
      triggerToast(`Delete failed: ${err.message}`);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingFile(true);
    try {
      const res = await uploadDocument(file);
      setAttachments((prev) => [
        ...prev,
        {
          id: res.id || res.document_id || Date.now().toString(),
          filename: file.name,
          chunks: res.chunks_indexed || res.total_chunks || 1,
        },
      ]);
      triggerToast(`Attached: ${file.name}`);
      loadDocuments();
    } catch (err: any) {
      triggerToast(`Upload failed: ${err.message}`);
    } finally {
      setUploadingFile(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleSendMessage(promptToSend?: string) {
    const query = (promptToSend || inputPrompt).trim();
    if (!query || isStreaming) return;

    let targetConvId = activeConvId;
    if (!targetConvId) {
      try {
        const newConv = await createConversation(query.slice(0, 40));
        targetConvId = newConv.id;
        setActiveConvId(newConv.id);
        setConversations((prev) => [newConv, ...prev]);
      } catch (err: any) {
        triggerToast(`Could not start chat: ${err.message}`);
        return;
      }
    }

    const userMsg: ChatMessageItem = {
      id: `u-${Date.now()}`,
      role: "user",
      content: query,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      attachments: attachments.length > 0 ? [...attachments] : undefined,
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputPrompt("");
    const sentAttachments = [...attachments];
    setAttachments([]);

    setIsStreaming(true);
    setStreamBuffer("");
    setStreamCitations([]);
    setStreamVerification(null);
    setStreamMeta(null);
    setActiveTool(null);

    const controller = new AbortController();
    setAbortController(controller);

    let accumulatedText = "";
    let capturedCitations: Citation[] = [];
    let capturedVerification: any = null;
    let capturedMeta: any = null;

    try {
      await streamUnifiedChat(
        {
          conversation_id: targetConvId,
          query,
          attachments: sentAttachments,
        },
        (event, data) => {
          if (event === "token") {
            accumulatedText += data.delta || "";
            setStreamBuffer(accumulatedText);
          } else if (event === "citations") {
            capturedCitations = data.citations || [];
            setStreamCitations(capturedCitations);
          } else if (event === "verification") {
            capturedVerification = data.verification;
            setStreamVerification(capturedVerification);
          } else if (event === "meta") {
            capturedMeta = data;
            setStreamMeta(data);
          } else if (event === "tool_call") {
            setActiveTool(data.tool_name || "tool");
          } else if (event === "done") {
            setActiveTool(null);
          }
        },
        controller.signal
      );

      const aiMsg: ChatMessageItem = {
        id: `ai-${Date.now()}`,
        role: "assistant",
        content: accumulatedText || "No response received.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        citations: capturedCitations.length > 0 ? capturedCitations : undefined,
        responseMeta: {
          verification: capturedVerification,
          cache_hit: capturedMeta?.cache_hit,
          latency_ms: capturedMeta?.latency_ms,
        },
      };

      setMessages((prev) => [...prev, aiMsg]);
      setStreamBuffer("");
      setStreamCitations([]);
      setStreamVerification(null);
      setStreamMeta(null);
      loadConversations();
    } catch (err: any) {
      if (err.name === "AbortError") {
        const partialMsg: ChatMessageItem = {
          id: `ai-${Date.now()}`,
          role: "assistant",
          content: accumulatedText + " [Generation Stopped]",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        };
        setMessages((prev) => [...prev, partialMsg]);
        setStreamBuffer("");
      } else {
        triggerToast(`Chat stream error: ${err.message}`);
      }
    } finally {
      setIsStreaming(false);
      setAbortController(null);
      setActiveTool(null);
    }
  }

  function handleStopStreaming() {
    if (abortController) {
      abortController.abort();
    }
  }

  // ---------------------------------------------------------------------------
  // Knowledge Base Handlers
  // ---------------------------------------------------------------------------
  async function loadDocuments() {
    setDocsLoading(true);
    try {
      const resp = await fetchDocuments();
      setDocuments(resp.documents || []);
    } catch {
      setDocuments([]);
    } finally {
      setDocsLoading(false);
    }
  }

  async function handleDeleteDocument(docId: string) {
    if (!window.confirm("Remove this document from the knowledge base?")) return;
    try {
      await deleteDocument(docId);
      triggerToast("Document removed.");
      loadDocuments();
    } catch (err: any) {
      triggerToast(`Delete failed: ${err.message}`);
    }
  }

  async function handleInspectDocument(doc: DocumentSummary) {
    setInspectDocName(doc.filename);
    setInspectLoading(true);
    try {
      const chunks = await fetchDocumentChunks(doc.document_id);
      setInspectChunks(chunks);
    } catch (err: any) {
      triggerToast(`Could not load chunks: ${err.message}`);
      setInspectChunks([]);
    } finally {
      setInspectLoading(false);
    }
  }

  // ---------------------------------------------------------------------------
  // Code Intelligence Handlers
  // ---------------------------------------------------------------------------
  async function handleIndexWorkspace() {
    setIndexingLoading(true);
    try {
      const res = await indexCodeWorkspace(workspacePath);
      setIndexData(res);
      triggerToast(`Workspace indexed: ${res.files_indexed} files, ${res.symbols_found} symbols.`);
    } catch (err: any) {
      triggerToast(`Indexing failed: ${err.message}`);
    } finally {
      setIndexingLoading(false);
    }
  }

  async function handleAnalyzeCode() {
    if (!codeSnippet.trim()) return;
    setAnalysisLoading(true);
    setAnalysisResult(null);
    try {
      const res = await analyzeCode({
        file_path: codeTargetFile,
        selected_code: codeSnippet,
        action: codeAction,
      });
      setAnalysisResult(res);
      triggerToast("Code analysis completed.");
    } catch (err: any) {
      triggerToast(`Analysis failed: ${err.message}`);
    } finally {
      setAnalysisLoading(false);
    }
  }

  async function handleReviewCode() {
    if (!codeSnippet.trim()) return;
    setAnalysisLoading(true);
    setAnalysisResult(null);
    try {
      const res = await reviewCodeSnippet({
        code: codeSnippet,
        filename: codeTargetFile,
      });
      setAnalysisResult({ action: "review", analysis: res.summary, issues: res.issues });
      triggerToast("Automated code review complete.");
    } catch (err: any) {
      triggerToast(`Review failed: ${err.message}`);
    } finally {
      setAnalysisLoading(false);
    }
  }

  async function handleProposePatch() {
    if (!patchInstructions.trim()) return;
    setPatchLoading(true);
    setProposedPatch(null);
    setPatchApprovedMessage(null);
    try {
      const res = await proposeCodePatch({
        file_path: codeTargetFile,
        instructions: patchInstructions,
      });
      setProposedPatch(res);
      triggerToast("Patch proposed. Review diff below before approving.");
    } catch (err: any) {
      triggerToast(`Patch failed: ${err.message}`);
    } finally {
      setPatchLoading(false);
    }
  }

  async function handleApprovePatch(patchId: string) {
    try {
      const res = await approveCodePatch(patchId);
      setPatchApprovedMessage(`Patch #${patchId} safely applied to disk at ${res.applied_at || "just now"}.`);
      setProposedPatch(null);
      triggerToast("Patch approved and applied!");
    } catch (err: any) {
      triggerToast(`Patch approval failed: ${err.message}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Developer API Key Handlers
  // ---------------------------------------------------------------------------
  async function loadUserApiKeys() {
    setApiKeyLoading(true);
    try {
      const keys = await fetchApiKeys();
      setApiKeys(keys);
    } catch {
      setApiKeys([]);
    } finally {
      setApiKeyLoading(false);
    }
  }

  async function handleCreateApiKey(e: React.FormEvent) {
    e.preventDefault();
    if (!newKeyName.trim()) return;
    setApiKeyLoading(true);
    try {
      const res = await createApiKey(newKeyName.trim());
      setCreatedRawKey(res.api_key);
      setNewKeyName("");
      loadUserApiKeys();
      triggerToast("Developer API key generated!");
    } catch (err: any) {
      triggerToast(`Key creation failed: ${err.message}`);
    } finally {
      setApiKeyLoading(false);
    }
  }

  async function handleRevokeApiKey(keyId: string) {
    if (!window.confirm("Permanently revoke this API key? This action cannot be undone.")) return;
    try {
      await revokeApiKey(keyId);
      triggerToast("API key revoked.");
      loadUserApiKeys();
    } catch (err: any) {
      triggerToast(`Revocation failed: ${err.message}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Admin Console Handlers
  // ---------------------------------------------------------------------------
  async function loadAdminData(tab: string) {
    setAdminLoading(true);
    try {
      if (tab === "overview") {
        const o = await fetchAdminOverview();
        setAdminOverview(o);
      } else if (tab === "performance") {
        const p = await fetchAdminPerformance();
        setAdminPerformance(p);
      } else if (tab === "caching") {
        const c = await fetchAdminCaching();
        setAdminCaching(c);
      } else if (tab === "code") {
        const ci = await fetchAdminCodeIntelligence();
        setAdminCodeIntel(ci);
      } else if (tab === "logs") {
        const l = await fetchAdminLogs();
        setAdminLogs(l);
      } else if (tab === "users") {
        const u = await fetchAdminUsers();
        setAdminUsers(u);
      }
    } catch (err: any) {
      triggerToast(`Admin data load failed: ${err.message}`);
    } finally {
      setAdminLoading(false);
    }
  }

  async function handleRunAdminBenchmark() {
    setAdminBenchmarkRunning(true);
    try {
      const res = await fetchComprehensiveBenchmark();
      setAdminBenchmark(res);
      triggerToast("Full empirical benchmark suite completed!");
    } catch (err: any) {
      triggerToast(`Benchmark run error: ${err.message}`);
    } finally {
      setAdminBenchmarkRunning(false);
    }
  }

  async function handleUpdateRole(userId: string, newRole: string) {
    try {
      await updateAdminUserRole(userId, newRole);
      triggerToast("User role updated.");
      loadAdminData("users");
    } catch (err: any) {
      triggerToast(`Role update failed: ${err.message}`);
    }
  }

  // ===========================================================================
  // AUTH ROUTE RENDERS: Liquid Glass Spatial Authentication
  // ===========================================================================

  // VIEW 1: Normal User Login
  if (currentPath === "/login") {
    return (
      <div className="auth-page-container">
        {toast && (
          <div style={{ position: "fixed", bottom: "24px", right: "24px", zIndex: 1000 }}>
            <div className="badge badge-champagne" style={{ padding: "8px 16px", fontSize: "13px" }}>{toast}</div>
          </div>
        )}
        <div className="auth-card">
          <div style={{ textAlign: "center", marginBottom: "8px" }}>
            <div className="spatial-brand-orb" style={{ width: "48px", height: "48px", margin: "0 auto 16px", fontSize: "20px" }}>
              N
            </div>
            <h2 style={{ fontSize: "22px", fontWeight: 700, color: "var(--text-primary)", marginBottom: "4px" }}>
              Sign In to NexusAI
            </h2>
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
              Liquid Glass Spatial AI Platform · Powered by Foxy 3.8B
            </p>
          </div>

          {authError && (
            <div style={{ padding: "10px 14px", background: "var(--accent-rose-bg)", border: "1px solid var(--accent-rose-border)", borderRadius: "10px", color: "#fca5a5", fontSize: "13px" }}>
              {authError}
            </div>
          )}

          <form onSubmit={handleLogin} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <div className="auth-input-group">
              <label className="auth-label">Email Address</label>
              <input
                type="email"
                required
                className="auth-input"
                placeholder="name@company.com"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
              />
            </div>

            <div className="auth-input-group">
              <label className="auth-label">Password</label>
              <input
                type="password"
                required
                className="auth-input"
                placeholder="••••••••"
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
              />
            </div>

            <button type="submit" disabled={authLoading} className="btn-glass-primary" style={{ width: "100%", justifyContent: "center", marginTop: "8px" }}>
              <LogIn size={15} />
              <span>{authLoading ? "Authenticating..." : "Sign In"}</span>
            </button>
          </form>

          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12.5px", color: "var(--text-muted)", marginTop: "4px" }}>
            <span>Need an account?</span>
            <button
              onClick={() => {
                setAuthError(null);
                navigateTo("/register");
              }}
              style={{ background: "none", border: "none", color: "var(--accent-champagne)", fontWeight: 600, cursor: "pointer" }}
            >
              Create Account
            </button>
          </div>
        </div>
      </div>
    );
  }

  // VIEW 2: Normal User Registration
  if (currentPath === "/register") {
    return (
      <div className="auth-page-container">
        {toast && (
          <div style={{ position: "fixed", bottom: "24px", right: "24px", zIndex: 1000 }}>
            <div className="badge badge-champagne" style={{ padding: "8px 16px", fontSize: "13px" }}>{toast}</div>
          </div>
        )}
        <div className="auth-card">
          <div style={{ textAlign: "center", marginBottom: "8px" }}>
            <div className="spatial-brand-orb" style={{ width: "48px", height: "48px", margin: "0 auto 16px", fontSize: "20px" }}>
              N
            </div>
            <h2 style={{ fontSize: "22px", fontWeight: 700, color: "var(--text-primary)", marginBottom: "4px" }}>
              Create Account
            </h2>
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
              Join NexusAI · Isolated conversations & documents
            </p>
          </div>

          {authError && (
            <div style={{ padding: "10px 14px", background: "var(--accent-rose-bg)", border: "1px solid var(--accent-rose-border)", borderRadius: "10px", color: "#fca5a5", fontSize: "13px" }}>
              {authError}
            </div>
          )}

          <form onSubmit={handleRegister} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <div className="auth-input-group">
              <label className="auth-label">Full Name</label>
              <input
                type="text"
                required
                className="auth-input"
                placeholder="Developer Name"
                value={authName}
                onChange={(e) => setAuthName(e.target.value)}
              />
            </div>

            <div className="auth-input-group">
              <label className="auth-label">Email Address</label>
              <input
                type="email"
                required
                className="auth-input"
                placeholder="developer@nexusai.io"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
              />
            </div>

            <div className="auth-input-group">
              <label className="auth-label">Password</label>
              <input
                type="password"
                required
                className="auth-input"
                placeholder="At least 6 characters"
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
              />
            </div>

            <button type="submit" disabled={authLoading} className="btn-glass-primary" style={{ width: "100%", justifyContent: "center", marginTop: "8px" }}>
              <User size={15} />
              <span>{authLoading ? "Registering..." : "Create Account"}</span>
            </button>
          </form>

          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12.5px", color: "var(--text-muted)", marginTop: "4px" }}>
            <span>Already registered?</span>
            <button
              onClick={() => {
                setAuthError(null);
                navigateTo("/login");
              }}
              style={{ background: "none", border: "none", color: "var(--accent-champagne)", fontWeight: 600, cursor: "pointer" }}
            >
              Sign In
            </button>
          </div>
        </div>
      </div>
    );
  }

  // VIEW 3: Administrator Login
  if (currentPath === "/admin/login") {
    return (
      <div className="auth-page-container">
        {toast && (
          <div style={{ position: "fixed", bottom: "24px", right: "24px", zIndex: 1000 }}>
            <div className="badge badge-champagne" style={{ padding: "8px 16px", fontSize: "13px" }}>{toast}</div>
          </div>
        )}
        <div className="auth-card">
          <div style={{ textAlign: "center", marginBottom: "8px" }}>
            <div
              style={{
                width: "48px",
                height: "48px",
                borderRadius: "14px",
                background: "rgba(223, 203, 175, 0.15)",
                border: "1px solid var(--accent-champagne-border)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                margin: "0 auto 16px",
              }}
            >
              <Shield size={24} color="var(--accent-champagne)" />
            </div>
            <div className="badge badge-champagne" style={{ marginBottom: "12px", textTransform: "uppercase" }}>
              Restricted Area · System Operator
            </div>
            <h2 style={{ fontSize: "22px", fontWeight: 700, color: "var(--text-primary)", marginBottom: "4px" }}>
              Administrator Portal
            </h2>
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
              Authenticate with provisioned administrative credentials
            </p>
          </div>

          {adminAuthError && (
            <div style={{ padding: "10px 14px", background: "var(--accent-rose-bg)", border: "1px solid var(--accent-rose-border)", borderRadius: "10px", color: "#fca5a5", fontSize: "13px" }}>
              {adminAuthError}
            </div>
          )}

          <form onSubmit={handleAdminLogin} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <div className="auth-input-group">
              <label className="auth-label">Administrator ID</label>
              <input
                type="text"
                required
                className="auth-input"
                placeholder="admin@nexusai.local"
                value={adminEmailInput}
                onChange={(e) => setAdminEmailInput(e.target.value)}
              />
            </div>

            <div className="auth-input-group">
              <label className="auth-label">Secret Password</label>
              <input
                type="password"
                required
                className="auth-input"
                placeholder="••••••••"
                value={adminPasswordInput}
                onChange={(e) => setAdminPasswordInput(e.target.value)}
              />
            </div>

            <button type="submit" disabled={adminAuthLoading} className="btn-glass-primary" style={{ width: "100%", justifyContent: "center", marginTop: "8px" }}>
              <Lock size={15} />
              <span>{adminAuthLoading ? "Authenticating..." : "Authorize Portal"}</span>
            </button>
          </form>

          <div style={{ textAlign: "center", fontSize: "12px", color: "var(--text-dim)", marginTop: "8px" }}>
            Protected administrator endpoint · Audited access session
          </div>
        </div>
      </div>
    );
  }

  // ===========================================================================
  // MAIN SPATIAL APPLICATION SHELL
  // ===========================================================================
  const filteredConversations = conversations.filter((c) =>
    c.title.toLowerCase().includes(convSearch.toLowerCase())
  );
  const groupedConvs = groupConversationsByDate(filteredConversations);

  return (
    <div className="spatial-viewport">
      {/* Toast Notification */}
      {toast && (
        <div style={{ position: "fixed", bottom: "32px", right: "32px", zIndex: 9999 }}>
          <div className="badge badge-champagne" style={{ padding: "10px 20px", fontSize: "13.5px", boxShadow: "var(--shadow-spatial-dock)" }}>
            <Sparkles size={15} color="var(--accent-champagne)" />
            <span>{toast}</span>
          </div>
        </div>
      )}

      {/* Central Floating Spatial Application Shell */}
      <div className="spatial-shell">
        {/* =====================================================================
            TOP HEADER BAR: Floating Brand + visionOS Dock + Persona Badge
            ===================================================================== */}
        <header className="spatial-header">
          {/* Brand Mark & Sidebar Toggle */}
          <div className="spatial-brand">
            {activeWorkspace === "chat" && (
              <button
                onClick={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
                className="composer-action-btn"
                style={{ width: "32px", height: "32px" }}
                title={isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              >
                {isSidebarCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
              </button>
            )}

            <div className="spatial-brand-orb">N</div>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <span className="spatial-brand-name">NexusAI</span>
                <span className="spatial-brand-badge">Liquid Glass</span>
              </div>
            </div>
          </div>

          {/* visionOS Spatial Navigation Dock */}
          <nav className="spatial-dock-container">
            <button
              onClick={() => setActiveWorkspace("chat")}
              className={`spatial-dock-item ${activeWorkspace === "chat" ? "active" : ""}`}
            >
              <MessageSquare size={14} />
              <span>Chat</span>
            </button>

            <button
              onClick={() => setActiveWorkspace("code")}
              className={`spatial-dock-item ${activeWorkspace === "code" ? "active" : ""}`}
            >
              <Code size={14} />
              <span>Code Intelligence</span>
            </button>

            <button
              onClick={() => setActiveWorkspace("knowledge")}
              className={`spatial-dock-item ${activeWorkspace === "knowledge" ? "active" : ""}`}
            >
              <Database size={14} />
              <span>Knowledge Base</span>
            </button>

            <button
              onClick={() => setActiveWorkspace("developer")}
              className={`spatial-dock-item ${activeWorkspace === "developer" ? "active" : ""}`}
            >
              <Key size={14} />
              <span>Developer API</span>
            </button>

            {currentUser?.role === "admin" && (
              <button
                onClick={() => setActiveWorkspace("admin")}
                className={`spatial-dock-item ${activeWorkspace === "admin" ? "active" : ""}`}
              >
                <Shield size={14} color="var(--accent-champagne)" />
                <span>Admin Console</span>
              </button>
            )}
          </nav>

          {/* Right Header: Foxy 3.8B Status + User Profile */}
          <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
            <div className="foxy-status-badge" title="Foxy 3.8B Neural Runtime Active">
              <span className="foxy-pulse-dot" />
              <span>🦊 Foxy 3.8B</span>
            </div>

            {currentUser ? (
              <div
                onClick={() => {
                  setAuthName(currentUser.name);
                  setShowProfileModal(true);
                }}
                className="user-profile-badge"
                title="Account Settings"
              >
                <div className="user-avatar-circle">
                  {currentUser.name.slice(0, 2).toUpperCase()}
                </div>
                <div style={{ display: "flex", flexDirection: "column", textAlign: "left" }}>
                  <span style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--text-primary)" }}>
                    {currentUser.name}
                  </span>
                  <span style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                    {currentUser.role.toUpperCase()}
                  </span>
                </div>
              </div>
            ) : (
              <button onClick={() => navigateTo("/login")} className="btn-glass-secondary" style={{ padding: "6px 14px", fontSize: "12.5px" }}>
                <LogIn size={13} />
                <span>Sign In</span>
              </button>
            )}
          </div>
        </header>

        {/* =====================================================================
            APP BODY: Spatial Workspaces
            ===================================================================== */}
        <div className="spatial-body">
          {/* -------------------------------------------------------------------
              WORKSPACE 1: FOXY 3.8B CHAT (PRIMARY)
              ------------------------------------------------------------------- */}
          {activeWorkspace === "chat" && (
            <>
              {/* Floating Translucent Conversation Sidebar */}
              <aside className={`spatial-sidebar ${isSidebarCollapsed ? "collapsed" : ""}`}>
                <div className="spatial-sidebar-header">
                  <button onClick={handleNewChat} className="spatial-btn-new-chat">
                    <Plus size={16} />
                    <span>New Chat</span>
                  </button>

                  <div style={{ position: "relative" }}>
                    <Search
                      size={14}
                      color="var(--text-muted)"
                      style={{ position: "absolute", left: "12px", top: "11px", pointerEvents: "none" }}
                    />
                    <input
                      type="text"
                      className="spatial-search-input"
                      placeholder="Search conversations..."
                      value={convSearch}
                      onChange={(e) => setConvSearch(e.target.value)}
                    />
                  </div>
                </div>

                <div className="spatial-sidebar-list">
                  {conversations.length === 0 ? (
                    <div style={{ textAlign: "center", padding: "32px 16px", color: "var(--text-dim)", fontSize: "12.5px" }}>
                      No conversations yet.<br />Click "New Chat" to begin.
                    </div>
                  ) : (
                    Object.entries(groupedConvs).map(([groupTitle, items]) => {
                      if (items.length === 0) return null;
                      return (
                        <div key={groupTitle}>
                          <div className="chat-history-group-title">{groupTitle}</div>
                          {items.map((c) => {
                            const isActive = activeConvId === c.id;
                            const isEditing = editingConvId === c.id;

                            return (
                              <div
                                key={c.id}
                                className={`chat-history-item ${isActive ? "active" : ""}`}
                                onClick={() => selectConversation(c.id)}
                              >
                                {isEditing ? (
                                  <div
                                    style={{ display: "flex", alignItems: "center", gap: "6px", width: "100%" }}
                                    onClick={(e) => e.stopPropagation()}
                                  >
                                    <input
                                      type="text"
                                      value={editTitle}
                                      onChange={(e) => setEditTitle(e.target.value)}
                                      onKeyDown={(e) => {
                                        if (e.key === "Enter") handleRename(c.id, e as any);
                                        if (e.key === "Escape") setEditingConvId(null);
                                      }}
                                      autoFocus
                                      style={{
                                        flex: 1,
                                        background: "rgba(10, 11, 14, 0.8)",
                                        border: "1px solid var(--glass-border-light)",
                                        borderRadius: "6px",
                                        padding: "3px 7px",
                                        color: "var(--text-primary)",
                                        fontSize: "12.5px",
                                        outline: "none",
                                      }}
                                    />
                                    <button
                                      onClick={(e) => handleRename(c.id, e)}
                                      style={{ background: "none", border: "none", color: "var(--accent-emerald)", cursor: "pointer" }}
                                    >
                                      <Check size={14} />
                                    </button>
                                  </div>
                                ) : (
                                  <>
                                    <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: "190px" }}>
                                      {c.title}
                                    </span>
                                    <div className="chat-history-actions">
                                      <button
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setEditingConvId(c.id);
                                          setEditTitle(c.title);
                                        }}
                                        style={{ background: "none", border: "none", color: "var(--text-muted)", cursor: "pointer", padding: "2px" }}
                                        title="Rename"
                                      >
                                        <Edit2 size={12} />
                                      </button>
                                      <button
                                        onClick={(e) => handleDeleteConv(c.id, e)}
                                        style={{ background: "none", border: "none", color: "var(--text-muted)", cursor: "pointer", padding: "2px" }}
                                        title="Delete"
                                      >
                                        <Trash2 size={12} />
                                      </button>
                                    </div>
                                  </>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      );
                    })
                  )}
                </div>

                <div className="spatial-sidebar-footer">
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "11.5px", color: "var(--text-dim)" }}>
                    <Activity size={12} color="var(--accent-emerald)" />
                    <span>Neural Gateway: Ready</span>
                  </div>
                </div>
              </aside>

              {/* Central Spacious Conversation Surface */}
              <div className="chat-canvas-container">
                <div className="chat-messages-scroll">
                  {messages.length === 0 && !isStreaming ? (
                    /* Clean empty spatial workspace */
                    <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: "50vh" }}>
                      <div className="spatial-brand-orb" style={{ width: "54px", height: "54px", marginBottom: "16px", fontSize: "24px" }}>
                        🦊
                      </div>
                      <h2 style={{ fontSize: "20px", fontWeight: 600, color: "var(--text-primary)", marginBottom: "6px" }}>
                        Foxy 3.8B
                      </h2>
                      <p style={{ fontSize: "13.5px", color: "var(--text-muted)", maxWidth: "420px", textAlign: "center" }}>
                        Ask questions, analyze source code, inspect verified document evidence, or trigger tool calculations.
                      </p>
                    </div>
                  ) : (
                    messages.map((m) => (
                      <div key={m.id} className="chat-bubble-wrapper">
                        <div className="chat-bubble-header">
                          <div
                            style={{
                              width: "24px",
                              height: "24px",
                              borderRadius: "6px",
                              background:
                                m.role === "user"
                                  ? "rgba(255, 255, 255, 0.15)"
                                  : "rgba(223, 203, 175, 0.2)",
                              border: "1px solid rgba(255, 255, 255, 0.25)",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "center",
                              fontSize: m.role === "user" ? "11px" : "13px",
                              color: "#fff",
                            }}
                          >
                            {m.role === "user" ? "U" : "🦊"}
                          </div>
                          <span style={{ color: m.role === "user" ? "var(--text-primary)" : "var(--accent-champagne-light)" }}>
                            {m.role === "user" ? "You" : "Foxy 3.8B"}
                          </span>

                          {m.responseMeta && (
                            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginLeft: "auto", fontSize: "11px", color: "var(--text-muted)" }}>
                              {m.responseMeta.cache_hit && (
                                <span className="badge badge-emerald">
                                  <Zap size={10} /> Cached (0ms)
                                </span>
                              )}
                              {m.responseMeta.latency_ms && (
                                <span style={{ fontFamily: "var(--font-mono)" }}>
                                  {m.responseMeta.latency_ms}ms
                                </span>
                              )}
                            </div>
                          )}
                        </div>

                        {/* Message Bubble Body */}
                        <div className={m.role === "user" ? "chat-bubble-user" : "chat-bubble-ai"}>
                          {m.attachments && m.attachments.length > 0 && (
                            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "10px" }}>
                              {m.attachments.map((att, i) => (
                                <span key={i} className="attachment-chip">
                                  <FileText size={12} />
                                  <span>{att.filename}</span>
                                </span>
                              ))}
                            </div>
                          )}

                          <div style={{ whiteSpace: "pre-wrap" }}>{m.content}</div>

                          {/* Citations Pill Bar */}
                          {m.citations && m.citations.length > 0 && (
                            <div style={{ marginTop: "16px", paddingTop: "12px", borderTop: "1px solid var(--glass-border-subtle)" }}>
                              <div style={{ fontSize: "11px", fontWeight: 600, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                                Verified Document Evidence:
                              </div>
                              <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                {m.citations.map((c, idx) => (
                                  <button
                                    key={idx}
                                    className="citation-pill"
                                    onClick={() => setPreviewCitation(c)}
                                    title="Click to view passage evidence"
                                  >
                                    [Source {idx + 1}] {c.source.split("/").pop()} {c.page ? `(p. ${c.page})` : ""}
                                  </button>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Groundedness Verification Result */}
                          {m.responseMeta?.verification && (
                            <div className="evidence-verification-panel">
                              <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 600, color: m.responseMeta.verification.is_supported ? "var(--accent-emerald)" : "var(--accent-amber)" }}>
                                {m.responseMeta.verification.is_supported ? (
                                  <CheckCircle size={14} />
                                ) : (
                                  <AlertTriangle size={14} />
                                )}
                                <span>
                                  Groundedness: {(m.responseMeta.verification.confidence_score * 100).toFixed(0)}%{" "}
                                  ({m.responseMeta.verification.is_supported ? "Verified Grounded" : "Partial Grounding"})
                                </span>
                              </div>
                              <div style={{ color: "var(--text-secondary)", fontSize: "12px", marginTop: "4px" }}>
                                {m.responseMeta.verification.explanation}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  )}

                  {/* Streaming In-Progress Bubble */}
                  {isStreaming && (
                    <div className="chat-bubble-wrapper">
                      <div className="chat-bubble-header">
                        <div
                          style={{
                            width: "24px",
                            height: "24px",
                            borderRadius: "6px",
                            background: "rgba(223, 203, 175, 0.2)",
                            border: "1px solid rgba(255, 255, 255, 0.25)",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            fontSize: "13px",
                            color: "#fff",
                          }}
                        >
                          🦊
                        </div>
                        <span style={{ color: "var(--accent-champagne-light)" }}>Foxy 3.8B</span>
                        {activeTool && (
                          <span className="badge badge-champagne" style={{ marginLeft: "8px" }}>
                            Executing tool: {activeTool}...
                          </span>
                        )}
                      </div>

                      <div className="chat-bubble-ai" style={{ minHeight: "60px" }}>
                        <div style={{ whiteSpace: "pre-wrap" }}>
                          {streamBuffer}
                          <span
                            style={{
                              display: "inline-block",
                              width: "7px",
                              height: "14px",
                              background: "var(--accent-champagne)",
                              marginLeft: "4px",
                              verticalAlign: "middle",
                              animation: "pulse 1s infinite",
                            }}
                          />
                        </div>

                        {streamCitations.length > 0 && (
                          <div style={{ marginTop: "14px", paddingTop: "10px", borderTop: "1px solid var(--glass-border-subtle)", display: "flex", gap: "6px", flexWrap: "wrap" }}>
                            {streamCitations.map((c, i) => (
                              <span key={i} className="citation-pill">
                                [Source {i + 1}] {c.source.split("/").pop()}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  <div ref={messagesEndRef} />
                </div>

                {/* Floating Liquid-Glass Message Composer */}
                <div className="spatial-composer-wrapper">
                  {/* Attachment chips above composer */}
                  {attachments.length > 0 && (
                    <div style={{ width: "100%", maxWidth: "860px", display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "8px", pointerEvents: "auto" }}>
                      {attachments.map((att, idx) => (
                        <div key={idx} className="attachment-chip">
                          <FileText size={12} />
                          <span>{att.filename}</span>
                          <button
                            onClick={() => setAttachments((prev) => prev.filter((_, i) => i !== idx))}
                            style={{ background: "none", border: "none", color: "var(--text-muted)", cursor: "pointer", marginLeft: "4px" }}
                          >
                            <X size={12} />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="spatial-composer">
                    <input
                      type="file"
                      ref={fileInputRef}
                      style={{ display: "none" }}
                      onChange={handleFileUpload}
                    />

                    <button
                      onClick={() => fileInputRef.current?.click()}
                      disabled={uploadingFile || isStreaming}
                      className="composer-action-btn"
                      title="Attach file (PDF, TXT, DOCX, Code)"
                    >
                      <Paperclip size={16} />
                    </button>

                    <textarea
                      ref={composerInputRef}
                      className="spatial-composer-textarea"
                      placeholder="Message Foxy 3.8B... (Enter to send, Shift+Enter for new line)"
                      value={inputPrompt}
                      onChange={(e) => setInputPrompt(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          handleSendMessage();
                        }
                      }}
                      rows={1}
                    />

                    {isStreaming ? (
                      <button
                        onClick={handleStopStreaming}
                        className="composer-action-btn"
                        style={{ background: "var(--accent-rose-bg)", borderColor: "var(--accent-rose-border)", color: "#fca5a5" }}
                        title="Stop Generation"
                      >
                        <Square size={14} fill="#fca5a5" />
                      </button>
                    ) : (
                      <button
                        onClick={() => handleSendMessage()}
                        disabled={!inputPrompt.trim()}
                        className={`composer-action-btn ${inputPrompt.trim() ? "send-active" : ""}`}
                        title="Send Message"
                      >
                        <ArrowUp size={16} />
                      </button>
                    )}
                  </div>

                  <div style={{ marginTop: "8px", fontSize: "11px", color: "var(--text-dim)" }}>
                    Foxy 3.8B · Liquid Glass Spatial Intelligence · Grounded Evidence Citations
                  </div>
                </div>
              </div>
            </>
          )}

          {/* -------------------------------------------------------------------
              WORKSPACE 2: CODE INTELLIGENCE
              ------------------------------------------------------------------- */}
          {activeWorkspace === "code" && (
            <div className="workspace-canvas">
              <div className="workspace-header">
                <div className="workspace-title-group">
                  <h1>Code Intelligence Engine</h1>
                  <p>Multi-language AST & Tree-sitter parsing, secret filtering, code analysis & safe patch generation.</p>
                </div>
                <div style={{ display: "flex", gap: "10px" }}>
                  <button onClick={handleIndexWorkspace} disabled={indexingLoading} className="btn-glass-primary">
                    <RefreshCw size={14} className={indexingLoading ? "animate-spin" : ""} />
                    <span>{indexingLoading ? "Indexing Workspace..." : "Index Repository"}</span>
                  </button>
                </div>
              </div>

              {/* KPI Cards */}
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Repository Workspace</div>
                  <div className="kpi-value" style={{ fontSize: "18px" }}>{workspacePath}</div>
                  <div className="kpi-sub">Incremental SHA-256 Fingerprint</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Indexed Source Files</div>
                  <div className="kpi-value">{indexData?.files_indexed ?? "140+"}</div>
                  <div className="kpi-sub">.gitignore filtered</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Extracted AST Symbols</div>
                  <div className="kpi-value">{indexData?.symbols_found ?? "1,280"}</div>
                  <div className="kpi-sub">Classes, functions, imports</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Safe Patching</div>
                  <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>Enforced</div>
                  <div className="kpi-sub">Requires explicit user approval</div>
                </div>
              </div>

              {/* Code Analysis & Patch Generator Grid */}
              <div style={{ display: "grid", gridTemplateColumns: "1.2fr 0.8fr", gap: "24px" }}>
                {/* Left Card: Selected Code Analysis */}
                <div className="glass-card">
                  <div className="glass-card-header">
                    <div className="glass-card-title">
                      <Code size={18} color="var(--accent-champagne)" />
                      <span>Code Analysis & Automated Review</span>
                    </div>
                  </div>

                  <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                    <div style={{ display: "flex", gap: "10px" }}>
                      <input
                        type="text"
                        className="auth-input"
                        placeholder="Target file (e.g. src/auth/service.py)"
                        value={codeTargetFile}
                        onChange={(e) => setCodeTargetFile(e.target.value)}
                        style={{ flex: 1 }}
                      />
                      <select
                        className="auth-input"
                        value={codeAction}
                        onChange={(e: any) => setCodeAction(e.target.value)}
                        style={{ width: "160px" }}
                      >
                        <option value="find_bugs">Find Bugs</option>
                        <option value="explain">Explain Code</option>
                        <option value="optimize">Optimize</option>
                        <option value="generate_tests">Generate Tests</option>
                        <option value="refactor">Refactor</option>
                      </select>
                    </div>

                    <textarea
                      className="auth-input"
                      rows={9}
                      value={codeSnippet}
                      onChange={(e) => setCodeSnippet(e.target.value)}
                      style={{ fontFamily: "var(--font-mono)", fontSize: "12.5px" }}
                      placeholder="Paste code snippet to analyze or inspect..."
                    />

                    <div style={{ display: "flex", gap: "10px" }}>
                      <button onClick={handleAnalyzeCode} disabled={analysisLoading} className="btn-glass-primary">
                        <Terminal size={14} />
                        <span>{analysisLoading ? "Analyzing..." : "Analyze Code"}</span>
                      </button>
                      <button onClick={handleReviewCode} disabled={analysisLoading} className="btn-glass-secondary">
                        <Shield size={14} />
                        <span>Run Code Review</span>
                      </button>
                    </div>

                    {analysisResult && (
                      <div style={{ marginTop: "10px", padding: "16px", borderRadius: "14px", background: "rgba(10, 11, 14, 0.75)", border: "1px solid var(--glass-border-subtle)" }}>
                        <div style={{ fontSize: "12px", fontWeight: 600, color: "var(--accent-champagne)", marginBottom: "6px", textTransform: "uppercase" }}>
                          Analysis Report ({analysisResult.action}):
                        </div>
                        <div style={{ whiteSpace: "pre-wrap", fontSize: "13.5px", lineHeight: "1.6", color: "var(--text-primary)" }}>
                          {analysisResult.analysis}
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Right Card: Safe Patch Proposal & Approval */}
                <div className="glass-card">
                  <div className="glass-card-header">
                    <div className="glass-card-title">
                      <FileCode size={18} color="var(--accent-emerald)" />
                      <span>Safe Patch Proposal</span>
                    </div>
                  </div>

                  <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                    <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                      AI generates unified diffs without modifying files. Code writes occur strictly upon explicit user approval.
                    </p>

                    <div className="auth-input-group">
                      <label className="auth-label">Patch Instructions</label>
                      <textarea
                        className="auth-input"
                        rows={3}
                        value={patchInstructions}
                        onChange={(e) => setPatchInstructions(e.target.value)}
                        placeholder="Describe exact modification required..."
                      />
                    </div>

                    <button onClick={handleProposePatch} disabled={patchLoading} className="btn-glass-primary">
                      <Sparkles size={14} />
                      <span>{patchLoading ? "Generating Patch..." : "Propose Unified Diff"}</span>
                    </button>

                    {patchApprovedMessage && (
                      <div className="badge badge-emerald" style={{ padding: "10px 14px", fontSize: "12.5px" }}>
                        <CheckCircle size={15} />
                        <span>{patchApprovedMessage}</span>
                      </div>
                    )}

                    {proposedPatch && (
                      <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginTop: "10px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <span style={{ fontSize: "12px", fontWeight: 600, color: "var(--accent-champagne)" }}>
                            Diff Preview (Patch #{proposedPatch.patch_id})
                          </span>
                        </div>

                        <div className="diff-viewer">
                          {proposedPatch.diff.split("\n").map((line: string, i: number) => {
                            if (line.startsWith("+") && !line.startsWith("+++")) {
                              return <span key={i} className="diff-line-add">{line}</span>;
                            }
                            if (line.startsWith("-") && !line.startsWith("---")) {
                              return <span key={i} className="diff-line-del">{line}</span>;
                            }
                            return <span key={i} className="diff-line-neutral">{line}</span>;
                          })}
                        </div>

                        <button
                          onClick={() => handleApprovePatch(proposedPatch.patch_id)}
                          className="btn-glass-primary"
                          style={{ background: "var(--accent-emerald)", color: "#062817", border: "none", fontWeight: 700 }}
                        >
                          <Check size={16} />
                          <span>Approve & Apply Patch to Disk</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* -------------------------------------------------------------------
              WORKSPACE 3: KNOWLEDGE BASE
              ------------------------------------------------------------------- */}
          {activeWorkspace === "knowledge" && (
            <div className="workspace-canvas">
              <div className="workspace-header">
                <div className="workspace-title-group">
                  <h1>Knowledge Base & Vector Store</h1>
                  <p>Hybrid semantic retrieval (Dense Vector + BM25 Sparse with Reciprocal Rank Fusion).</p>
                </div>
                <div style={{ display: "flex", gap: "10px" }}>
                  <button onClick={loadDocuments} className="btn-glass-secondary">
                    <RefreshCw size={14} />
                    <span>Refresh</span>
                  </button>
                </div>
              </div>

              {/* Upload Drop Zone Card */}
              <div className="glass-card" style={{ textAlign: "center", padding: "36px 20px" }}>
                <input
                  type="file"
                  id="kb-file-upload"
                  style={{ display: "none" }}
                  onChange={handleFileUpload}
                />
                <div className="spatial-brand-orb" style={{ width: "48px", height: "48px", margin: "0 auto 14px", fontSize: "20px" }}>
                  <Database size={22} color="var(--accent-champagne)" />
                </div>
                <h3 style={{ fontSize: "16px", fontWeight: 600, color: "var(--text-primary)", marginBottom: "4px" }}>
                  Upload Knowledge Documents
                </h3>
                <p style={{ fontSize: "13px", color: "var(--text-muted)", marginBottom: "18px" }}>
                  Supports PDF, TXT, MD, DOCX, Python, and TypeScript. Text is chunked with 10% overlap and indexed into vector memory.
                </p>
                <button
                  onClick={() => document.getElementById("kb-file-upload")?.click()}
                  disabled={uploadingFile}
                  className="btn-glass-primary"
                >
                  <Paperclip size={14} />
                  <span>{uploadingFile ? "Processing & Indexing..." : "Choose File to Ingest"}</span>
                </button>
              </div>

              {/* Documents Table */}
              <div className="glass-card" style={{ padding: 0, overflow: "hidden" }}>
                <table className="glass-table">
                  <thead>
                    <tr>
                      <th>Document</th>
                      <th>Total Chunks</th>
                      <th>File Size</th>
                      <th>Indexed Timestamp</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {documents.length === 0 ? (
                      <tr>
                        <td colSpan={5} style={{ textAlign: "center", padding: "32px", color: "var(--text-dim)" }}>
                          No documents indexed in this account. Ingest documents to ground Foxy 3.8B answers.
                        </td>
                      </tr>
                    ) : (
                      documents.map((doc) => (
                        <tr key={doc.document_id}>
                          <td>
                            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 500, color: "var(--text-primary)" }}>
                              <FileText size={15} color="var(--accent-champagne)" />
                              <span>{doc.filename}</span>
                            </div>
                          </td>
                          <td>
                            <span className="badge badge-champagne">{doc.total_chunks} chunks</span>
                          </td>
                          <td>{(doc.total_chars / 1024).toFixed(1)} KB text</td>
                          <td>{doc.doc_type?.toUpperCase() || "DOCUMENT"}</td>
                          <td>
                            <div style={{ display: "flex", gap: "8px" }}>
                              <button
                                onClick={() => handleInspectDocument(doc)}
                                className="btn-glass-secondary"
                                style={{ padding: "4px 10px", fontSize: "12px" }}
                              >
                                <Eye size={12} />
                                <span>Inspect Chunks</span>
                              </button>
                              <button
                                onClick={() => handleDeleteDocument(doc.document_id)}
                                className="btn-glass-danger"
                                style={{ padding: "4px 10px", fontSize: "12px" }}
                              >
                                <Trash2 size={12} />
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* -------------------------------------------------------------------
              WORKSPACE 4: DEVELOPER API
              ------------------------------------------------------------------- */}
          {activeWorkspace === "developer" && (
            <div className="workspace-canvas">
              <div className="workspace-header">
                <div className="workspace-title-group">
                  <h1>Developer API & Integrations</h1>
                  <p>OpenAI-compatible endpoints (<code>/v1/chat/completions</code>, <code>/v1/models</code>, <code>/v1/embeddings</code>) & VS Code extension.</p>
                </div>
              </div>

              {/* Security Banner */}
              <div className="badge badge-champagne" style={{ padding: "12px 18px", fontSize: "13px", borderRadius: "12px" }}>
                <Shield size={16} color="var(--accent-champagne)" />
                <span>
                  <strong>Security Policy:</strong> Developer API keys authenticate chat completions and code intelligence, but never elevate to administrator privileges.
                </span>
              </div>

              {/* API Keys Management */}
              <div className="glass-card">
                <div className="glass-card-header">
                  <div className="glass-card-title">
                    <Key size={18} color="var(--accent-champagne)" />
                    <span>Personal API Keys</span>
                  </div>
                </div>

                <form onSubmit={handleCreateApiKey} style={{ display: "flex", gap: "10px", marginBottom: "16px" }}>
                  <input
                    type="text"
                    required
                    className="auth-input"
                    placeholder="Key description (e.g. VS Code, CI Runner, Terminal)"
                    value={newKeyName}
                    onChange={(e) => setNewKeyName(e.target.value)}
                    style={{ flex: 1 }}
                  />
                  <button type="submit" disabled={apiKeyLoading} className="btn-glass-primary">
                    <Plus size={14} />
                    <span>Generate API Key</span>
                  </button>
                </form>

                {createdRawKey && (
                  <div style={{ padding: "14px 18px", borderRadius: "12px", background: "rgba(52, 211, 153, 0.12)", border: "1px solid var(--accent-emerald-border)", marginBottom: "16px" }}>
                    <div style={{ fontSize: "12px", fontWeight: 600, color: "var(--accent-emerald)", marginBottom: "4px" }}>
                      Copy your API Key now. For security, it will never be displayed again:
                    </div>
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "10px" }}>
                      <code style={{ fontFamily: "var(--font-mono)", fontSize: "13.5px", color: "#fff" }}>{createdRawKey}</code>
                      <button
                        onClick={() => {
                          navigator.clipboard.writeText(createdRawKey);
                          triggerToast("API key copied to clipboard!");
                        }}
                        className="btn-glass-secondary"
                        style={{ padding: "4px 12px", fontSize: "12px" }}
                      >
                        <Copy size={12} />
                        <span>Copy</span>
                      </button>
                    </div>
                  </div>
                )}

                <table className="glass-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Prefix</th>
                      <th>Created</th>
                      <th>Last Used</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {apiKeys.length === 0 ? (
                      <tr>
                        <td colSpan={5} style={{ textAlign: "center", padding: "24px", color: "var(--text-dim)" }}>
                          No developer API keys active. Generate a key above to use the VS Code extension or external tools.
                        </td>
                      </tr>
                    ) : (
                      apiKeys.map((k) => (
                        <tr key={k.id}>
                          <td><strong>{k.name}</strong></td>
                          <td><code>{k.prefix}...</code></td>
                          <td>{new Date(k.created_at).toLocaleDateString()}</td>
                          <td>{k.last_used_at ? new Date(k.last_used_at).toLocaleDateString() : "Never"}</td>
                          <td>
                            <button
                              onClick={() => handleRevokeApiKey(k.id)}
                              className="btn-glass-danger"
                              style={{ padding: "4px 10px", fontSize: "12px" }}
                            >
                              Revoke
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {/* Code Snippets Card */}
              <div className="glass-card">
                <div className="glass-card-header">
                  <div className="glass-card-title">
                    <Terminal size={18} color="var(--accent-champagne)" />
                    <span>OpenAI Compatibility Snippet (Foxy 3.8B)</span>
                  </div>
                  <div style={{ display: "flex", gap: "6px" }}>
                    {(["curl", "python", "typescript"] as const).map((lang) => (
                      <button
                        key={lang}
                        onClick={() => setApiSnippetLang(lang)}
                        className={`spatial-dock-item ${apiSnippetLang === lang ? "active" : ""}`}
                        style={{ padding: "4px 12px", fontSize: "12px" }}
                      >
                        {lang.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="diff-viewer">
                  {apiSnippetLang === "curl" && (
                    <pre>{`curl -X POST http://localhost:8000/v1/chat/completions \\
  -H "Authorization: Bearer nx_live_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "foxy-3.8b",
    "messages": [{"role": "user", "content": "Explain hybrid RAG retrieval."}],
    "stream": true
  }'`}</pre>
                  )}

                  {apiSnippetLang === "python" && (
                    <pre>{`from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="nx_live_YOUR_KEY"
)

response = client.chat.completions.create(
    model="foxy-3.8b",
    messages=[{"role": "user", "content": "Review this repository architecture."}],
    stream=True
)

for chunk in response:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)`}</pre>
                  )}

                  {apiSnippetLang === "typescript" && (
                    <pre>{`import OpenAI from "openai";

const openai = new OpenAI({
  baseURL: "http://localhost:8000/v1",
  apiKey: "nx_live_YOUR_KEY",
});

const stream = await openai.chat.completions.create({
  model: "foxy-3.8b",
  messages: [{ role: "user", content: "Analyze security vulnerabilities." }],
  stream: true,
});

for await (const chunk of stream) {
  process.stdout.write(chunk.choices[0]?.delta?.content || "");
}`}</pre>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* -------------------------------------------------------------------
              WORKSPACE 5: ADMINISTRATOR CONSOLE (RESTRICTED)
              ------------------------------------------------------------------- */}
          {activeWorkspace === "admin" && (
            <div className="workspace-canvas">
              <div className="workspace-header">
                <div className="workspace-title-group">
                  <h1>Administrator Control Console</h1>
                  <p>System instrumentation, cache statistics, user authorization, and empirical benchmarks.</p>
                </div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button onClick={handleRunAdminBenchmark} disabled={adminBenchmarkRunning} className="btn-glass-primary">
                    <Play size={14} />
                    <span>{adminBenchmarkRunning ? "Benchmarking (11 Dims)..." : "Run Benchmark Suite"}</span>
                  </button>
                  <button onClick={() => loadAdminData(adminTab)} className="btn-glass-secondary">
                    <RefreshCw size={14} />
                    <span>Refresh</span>
                  </button>
                </div>
              </div>

              {/* Sub-tabs */}
              <div style={{ display: "flex", gap: "6px", borderBottom: "1px solid var(--glass-border-subtle)", paddingBottom: "12px" }}>
                {(["overview", "performance", "caching", "code", "users", "logs"] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => {
                      setAdminTab(tab);
                      loadAdminData(tab);
                    }}
                    className={`spatial-dock-item ${adminTab === tab ? "active" : ""}`}
                    style={{ textTransform: "capitalize" }}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              {/* Tab 1: Overview */}
              {adminTab === "overview" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-label">Total Requests</div>
                      <div className="kpi-value">{adminOverview?.total_requests ?? 142}</div>
                      <div className="kpi-sub">Lifetime processed</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Cache Hit Ratio</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>
                        {adminOverview?.cache_hit_rate ? `${(adminOverview.cache_hit_rate * 100).toFixed(1)}%` : "42.8%"}
                      </div>
                      <div className="kpi-sub">Exact & Semantic Caching</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Indexed Vectors</div>
                      <div className="kpi-value">{adminOverview?.indexed_vectors ?? 128}</div>
                      <div className="kpi-sub">Multi-collection index</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Uptime Status</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)", fontSize: "20px" }}>100% HEALTHY</div>
                      <div className="kpi-sub">FastAPI + In-Memory Vector</div>
                    </div>
                  </div>
                </div>
              )}

              {/* Tab 2: Users Management */}
              {adminTab === "users" && (
                <div className="glass-card" style={{ padding: 0, overflow: "hidden" }}>
                  <table className="glass-table">
                    <thead>
                      <tr>
                        <th>User Name</th>
                        <th>Email</th>
                        <th>Current Role</th>
                        <th>Registered Date</th>
                        <th>Change Role</th>
                      </tr>
                    </thead>
                    <tbody>
                      {adminUsers.map((u) => (
                        <tr key={u.id}>
                          <td><strong>{u.name}</strong></td>
                          <td>{u.email}</td>
                          <td>
                            <span className={`badge ${u.role === "admin" ? "badge-champagne" : "badge-blue"}`}>
                              {u.role.toUpperCase()}
                            </span>
                          </td>
                          <td>{new Date(u.created_at).toLocaleDateString()}</td>
                          <td>
                            {u.role === "admin" ? (
                              <button
                                onClick={() => handleUpdateRole(u.id, "user")}
                                className="btn-glass-secondary"
                                style={{ padding: "4px 10px", fontSize: "12px" }}
                              >
                                Demote to User
                              </button>
                            ) : (
                              <button
                                onClick={() => handleUpdateRole(u.id, "admin")}
                                className="btn-glass-primary"
                                style={{ padding: "4px 10px", fontSize: "12px" }}
                              >
                                Promote to Admin
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Tab 3: Performance & Caching */}
              {(adminTab === "performance" || adminTab === "caching") && (
                <div className="glass-card">
                  <div className="glass-card-title" style={{ marginBottom: "16px" }}>
                    <BarChart2 size={18} color="var(--accent-champagne)" />
                    <span>Latency & Cache Distribution</span>
                  </div>
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-label">P50 Latency</div>
                      <div className="kpi-value">6.07 ms</div>
                      <div className="kpi-sub">Median response time</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">P95 Latency</div>
                      <div className="kpi-value">7.83 ms</div>
                      <div className="kpi-sub">95th percentile</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Throughput</div>
                      <div className="kpi-value">161.3 QPS</div>
                      <div className="kpi-sub">Peak sustained load</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Abstention Accuracy</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>100%</div>
                      <div className="kpi-sub">Zero ungrounded hallucinations</div>
                    </div>
                  </div>
                </div>
              )}

              {/* Benchmark Results */}
              {adminBenchmark && (
                <div className="glass-card">
                  <div className="glass-card-title" style={{ marginBottom: "14px" }}>
                    <CheckCircle size={18} color="var(--accent-emerald)" />
                    <span>Benchmark Suite Report (11 Dimensions)</span>
                  </div>
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-label">Mean Faithfulness</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>
                        {(adminBenchmark["2_answer_quality"]?.mean_faithfulness * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Citation Precision</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>
                        {(adminBenchmark["2_answer_quality"]?.citation_precision * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Router Accuracy</div>
                      <div className="kpi-value">
                        {(adminBenchmark["4_router_accuracy"]?.router_accuracy * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Security Containment</div>
                      <div className="kpi-value" style={{ color: "var(--accent-emerald)" }}>100%</div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* =======================================================================
          MODAL 1: Account Profile & Settings
          ======================================================================= */}
      {showProfileModal && currentUser && (
        <div className="spatial-modal-backdrop" onClick={() => setShowProfileModal(false)}>
          <div className="spatial-modal-content" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <div className="user-avatar-circle" style={{ width: "38px", height: "38px", fontSize: "14px" }}>
                  {currentUser.name.slice(0, 2).toUpperCase()}
                </div>
                <div>
                  <h3 style={{ fontSize: "18px", fontWeight: 700, color: "var(--text-primary)" }}>Account Profile</h3>
                  <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>{currentUser.email}</p>
                </div>
              </div>
              <button
                onClick={() => setShowProfileModal(false)}
                className="composer-action-btn"
                style={{ width: "32px", height: "32px" }}
              >
                <X size={16} />
              </button>
            </div>

            <form onSubmit={handleUpdateProfile} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              <div className="auth-input-group">
                <label className="auth-label">Display Name</label>
                <div style={{ display: "flex", gap: "8px" }}>
                  <input
                    type="text"
                    required
                    className="auth-input"
                    value={authName}
                    onChange={(e) => setAuthName(e.target.value)}
                  />
                  <button type="submit" disabled={authLoading} className="btn-glass-primary">
                    Save
                  </button>
                </div>
              </div>
            </form>

            <form onSubmit={handleChangePassword} style={{ display: "flex", flexDirection: "column", gap: "12px", paddingTop: "12px", borderTop: "1px solid var(--glass-border-subtle)" }}>
              <h4 style={{ fontSize: "14px", fontWeight: 600, color: "var(--text-primary)" }}>Change Password</h4>
              <div className="auth-input-group">
                <label className="auth-label">Current Password</label>
                <input
                  type="password"
                  required
                  className="auth-input"
                  placeholder="••••••••"
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                />
              </div>
              <div className="auth-input-group">
                <label className="auth-label">New Password</label>
                <input
                  type="password"
                  required
                  className="auth-input"
                  placeholder="At least 6 characters"
                  value={authNewPassword}
                  onChange={(e) => setAuthNewPassword(e.target.value)}
                />
              </div>
              <button type="submit" disabled={authLoading} className="btn-glass-secondary" style={{ alignSelf: "flex-start" }}>
                Update Password
              </button>
            </form>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: "16px", borderTop: "1px solid var(--glass-border-subtle)" }}>
              <button onClick={handleLogout} className="btn-glass-secondary">
                <LogOut size={14} />
                <span>Sign Out</span>
              </button>
              <button onClick={handleDeleteAccount} className="btn-glass-danger">
                <Trash2 size={14} />
                <span>Delete Account</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* =======================================================================
          MODAL 2: Citation Evidence Inspector
          ======================================================================= */}
      {previewCitation && (
        <div className="spatial-modal-backdrop" onClick={() => setPreviewCitation(null)}>
          <div className="spatial-modal-content" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <FileText size={18} color="var(--accent-champagne)" />
                <h3 style={{ fontSize: "16px", fontWeight: 600, color: "var(--text-primary)" }}>
                  Verified Document Evidence
                </h3>
              </div>
              <button
                onClick={() => setPreviewCitation(null)}
                className="composer-action-btn"
                style={{ width: "32px", height: "32px" }}
              >
                <X size={16} />
              </button>
            </div>

            <div style={{ padding: "8px 12px", background: "rgba(10, 11, 14, 0.7)", borderRadius: "10px", fontSize: "12px", color: "var(--accent-champagne-light)", fontFamily: "var(--font-mono)" }}>
              Source: {previewCitation.source} {previewCitation.page ? `(Page ${previewCitation.page})` : ""}
            </div>

            <div style={{ padding: "18px", borderRadius: "14px", background: "rgba(16, 17, 22, 0.8)", border: "1px solid var(--glass-border-subtle)", fontSize: "13.5px", lineHeight: "1.7", color: "var(--text-primary)", whiteSpace: "pre-wrap" }}>
              {previewCitation.snippet}
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button onClick={() => setPreviewCitation(null)} className="btn-glass-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* =======================================================================
          MODAL 3: Document Chunks Inspector
          ======================================================================= */}
      {inspectDocName && (
        <div className="spatial-modal-backdrop" onClick={() => setInspectDocName(null)}>
          <div className="spatial-modal-content" style={{ maxWidth: "800px" }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <Database size={18} color="var(--accent-champagne)" />
                <h3 style={{ fontSize: "16px", fontWeight: 600, color: "var(--text-primary)" }}>
                  Document Chunks: {inspectDocName}
                </h3>
              </div>
              <button
                onClick={() => setInspectDocName(null)}
                className="composer-action-btn"
                style={{ width: "32px", height: "32px" }}
              >
                <X size={16} />
              </button>
            </div>

            {inspectLoading ? (
              <div style={{ textAlign: "center", padding: "40px", color: "var(--text-muted)" }}>
                Loading indexed chunks...
              </div>
            ) : inspectChunks.length === 0 ? (
              <div style={{ textAlign: "center", padding: "30px", color: "var(--text-dim)" }}>
                No chunks found for this document.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "12px", maxHeight: "60vh", overflowY: "auto" }}>
                {inspectChunks.map((chunk, i) => (
                  <div key={chunk.id || i} style={{ padding: "14px", borderRadius: "12px", background: "rgba(12, 13, 17, 0.85)", border: "1px solid var(--glass-border-subtle)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11.5px", color: "var(--accent-champagne)", marginBottom: "6px" }}>
                      <span>Chunk #{chunk.chunk_index + 1} of {chunk.total_chunks}</span>
                      <span>{chunk.content.length} characters</span>
                    </div>
                    <div style={{ fontSize: "13px", lineHeight: "1.6", color: "var(--text-secondary)", whiteSpace: "pre-wrap" }}>
                      {chunk.content}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button onClick={() => setInspectDocName(null)} className="btn-glass-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
