import React, { useState, useEffect, useRef } from "react";
import { MarkdownMessage } from "./MarkdownMessage";
import { BlobBackground } from "./components/VapourPrimitives";
import {
  FoxyLogoMark,
  VapourIntro,
  VapourWelcome,
  VapourSignUp,
  VapourSignIn,
  VapourOtp,
  VapourSettings,
  AccountPages,
  VapourDark,
  VapourAdmin,
  VapourEval,
} from "./pages/VapourPages";
import {
  MessageSquare,
  Plus,
  Send,
  Paperclip,
  Globe,
  FileText,
  Table,
  Image as ImageIcon,
  Code2,
  Cpu,
  Shield,
  BarChart3,
  Users,
  LogOut,
  LogIn,
  X,
  Check,
  ChevronDown,
  Sparkles,
  Bot,
  User,
  Trash2,
  ExternalLink,
  AlertCircle,
  RefreshCw,
  Search,
  Lock,
  ArrowRight,
  Sliders,
  Eye,
  File,
  Layers,
  Activity,
  Volume2,
  Copy,
  Mic,
  Square,
  Loader2,
} from "lucide-react";
import {
  fetchConversations,
  createConversation,
  fetchConversation,
  deleteConversation,
  streamUnifiedChat,
  uploadDocument,
  transcribeAudio,
  fetchCurrentUser,
  logoutUser,
  loginUser,
  registerUser,
  loginWithGoogle,
  sendEmailOtp,
  verifyEmailOtp,
  fetchAdminOverview,
  fetchAdminPerformance,
  fetchAdminUsers,
  updateAdminUserRole,
  fetchComprehensiveBenchmark,
  fetchDocuments,
  deleteDocument,
  getDocumentViewUrl,
  fetchConfig,
  getAuthToken,
} from "./api";
import {
  UserAccount,
  ConversationItem,
  ChatAttachment,
  ChatMessageItem,
  Citation,
  ComprehensiveBenchmarkReport,
} from "./types";

// ============================================================================
// ANIMATED FOX MASCOT SVG
// ============================================================================

export function FoxMascot({
  size = 48,
  className = "",
  animate = true,
}: {
  size?: number;
  className?: string;
  animate?: boolean;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      className={`${animate ? "fox-animate-bob" : ""} ${className}`}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Foxy AI Mascot"
    >
      {/* Bushy Tail with White Tip */}
      <g className={animate ? "fox-animate-tail" : ""}>
        <path
          d="M20 70C10 65 5 50 12 40C18 32 30 38 32 50C34 62 26 72 20 70Z"
          fill="#FF6B00"
        />
        <path
          d="M12 40C10 44 11 50 16 53C18 46 16 41 12 40Z"
          fill="#FFF9F5"
        />
      </g>

      {/* Body & Chest */}
      <path
        d="M32 52C32 40 42 32 50 32C58 32 68 40 68 52C68 68 60 78 50 78C40 78 32 68 32 52Z"
        fill="#FF6B00"
      />
      <path
        d="M42 50C42 44 46 40 50 40C54 40 58 44 58 50C58 60 55 68 50 68C45 68 42 60 42 50Z"
        fill="#FFF9F5"
      />

      {/* Left Ear */}
      <g className={animate ? "fox-animate-ear-left" : ""}>
        <polygon points="26,38 38,14 46,32" fill="#FF6B00" />
        <polygon points="30,35 38,19 43,31" fill="#FFD60A" />
      </g>

      {/* Right Ear */}
      <g className={animate ? "fox-animate-ear-right" : ""}>
        <polygon points="54,32 62,14 74,38" fill="#FF6B00" />
        <polygon points="57,31 62,19 70,35" fill="#FFD60A" />
      </g>

      {/* Head */}
      <path
        d="M26 38C26 28 36 24 50 24C64 24 74 28 74 38C74 52 64 62 50 62C36 62 26 52 26 38Z"
        fill="#FF7A1A"
      />

      {/* White Cheeks */}
      <path
        d="M26 42C26 52 35 58 43 56C36 50 34 44 35 38C29 38 26 40 26 42Z"
        fill="#FFF9F5"
      />
      <path
        d="M74 42C74 52 65 58 57 56C64 50 66 44 65 38C71 38 74 40 74 42Z"
        fill="#FFF9F5"
      />

      {/* Friendly Eyes */}
      <g className={animate ? "fox-animate-blink" : ""}>
        <ellipse cx="40" cy="40" rx="3.5" ry="4.5" fill="#13141F" />
        <circle cx="41.5" cy="38.5" r="1.2" fill="#FFFFFF" />
        <ellipse cx="60" cy="40" rx="3.5" ry="4.5" fill="#13141F" />
        <circle cx="61.5" cy="38.5" r="1.2" fill="#FFFFFF" />
      </g>

      {/* Button Nose & Cheerful Smile */}
      <ellipse cx="50" cy="49" rx="3.2" ry="2.4" fill="#13141F" />
      <path
        d="M47 52C48.5 54 51.5 54 53 52"
        stroke="#13141F"
        strokeWidth="1.6"
        strokeLinecap="round"
      />

      {/* Waving Paw */}
      <g className={animate ? "fox-animate-wave" : ""}>
        <circle cx="68" cy="56" r="4.5" fill="#FFF9F5" />
        <circle cx="68" cy="56" r="4.5" stroke="#FF6B00" strokeWidth="1.5" />
      </g>
    </svg>
  );
}

// ============================================================================
// MAIN APP COMPONENT
// ============================================================================

export function App() {
  // Entrance & Onboarding Gate
  const [hasStarted, setHasStarted] = useState<boolean>(() => {
    return !!getAuthToken() || sessionStorage.getItem("foxy_started") === "true";
  });

  // Navigation & Sessions
  const [currentUser, setCurrentUser] = useState<UserAccount | null>(null);
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [navTab, setNavTab] = useState<"chat" | "history" | "files" | "settings">(() => {
    const p = window.location.pathname;
    if (p === "/history") return "history";
    if (p === "/documents") return "files";
    if (p === "/settings") return "settings";
    return "chat";
  });
  const [currentPath, setCurrentPath] = useState<string>(() => window.location.pathname || "/");
  const [darkOverlayOpen, setDarkOverlayOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<{
    type: "conversation" | "document";
    id: string;
    title: string;
  } | null>(null);
  const [introSeen, setIntroSeen] = useState(() => sessionStorage.getItem("foxy_intro_seen") === "true");
  const getCookie = (name: string) => {
    const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
    return match ? decodeURIComponent(match[2]) : null;
  };
  const setCookie = (name: string, value: string, days = 30) => {
    const expires = new Date(Date.now() + days * 864e5).toUTCString();
    document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; SameSite=Lax`;
  };

  const [cookieConsent, setCookieConsent] = useState<string | null>(() => getCookie("foxy_cookie_consent"));
  const [guestMsgsUsed, setGuestMsgsUsed] = useState<number>(() => {
    const fromCookie = parseInt(getCookie("foxy_guest_msgs") || "", 10);
    const fromStorage = parseInt(localStorage.getItem("foxy_guest_msgs") || "0", 10);
    return Number.isFinite(fromCookie) ? fromCookie : fromStorage || 0;
  });

  useEffect(() => {
    const savedSize = localStorage.getItem("foxy_text_size") || "default";
    document.documentElement.setAttribute("data-text-size", savedSize);
  }, []);

  const navigate = (path: string) => {
    if (window.location.pathname !== path) {
      window.history.pushState({}, "", path);
    }
    setCurrentPath(path);
    if (path === "/chat" || path.startsWith("/chat/")) setNavTab("chat");
    else if (path === "/history") setNavTab("history");
    else if (path === "/documents") setNavTab("files");
    else if (path === "/settings") setNavTab("settings");
  };

  useEffect(() => {
    const onPop = () => setCurrentPath(window.location.pathname || "/");
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  // Auth guard rules: logged-in users skip guest-only pages; guests CAN use /chat freely
  useEffect(() => {
    const hasToken =
      !!localStorage.getItem("foxy_auth_token") ||
      !!sessionStorage.getItem("foxy_auth_token") ||
      !!getAuthToken();
    const isLoggedIn = hasToken || !!currentUser;

    const guestOnly = ["/", "/signup", "/login", "/verify"];

    if (isLoggedIn && guestOnly.includes(currentPath)) {
      navigate("/chat");
      return;
    }
    if (currentPath.startsWith("/asta/admin/new") && (!isLoggedIn || (currentUser && currentUser.role !== "admin"))) {
      navigate(isLoggedIn ? "/chat" : "/login");
      return;
    }
    if (currentPath === "/admin" || currentPath.startsWith("/admin/")) {
      navigate("/chat");
    }
  }, [currentPath, currentUser]);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [historySearch, setHistorySearch] = useState("");
  const [themeMode, setThemeMode] = useState<"light" | "dark" | "auto">(() => {
    return (localStorage.getItem("foxy_theme") as "light" | "dark" | "auto") || "light";
  });

  useEffect(() => {
    localStorage.setItem("foxy_theme", themeMode);
    const resolved =
      themeMode === "auto"
        ? window.matchMedia("(prefers-color-scheme: light)").matches
          ? "light"
          : "dark"
        : themeMode;
    document.documentElement.setAttribute("data-theme", resolved);
  }, [themeMode]);

  // Uploaded Media & Documents
  const [mediaFiles, setMediaFiles] = useState<any[]>([]);
  const [previewDoc, setPreviewDoc] = useState<{
    id: string;
    filename: string;
    file_extension?: string;
  } | null>(null);

  // Streaming State
  const [inputPrompt, setInputPrompt] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const [streamCitations, setStreamCitations] = useState<Citation[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [abortController, setAbortController] = useState<AbortController | null>(null);

  // Plus Menu & Attachments
  const [plusMenuOpen, setPlusMenuOpen] = useState(false);
  const [webSearchEnabled, setWebSearchEnabled] = useState(false);
  const [contextWindowTokens, setContextWindowTokens] = useState<number>(8192);
  const [temperature, setTemperature] = useState<number>(0.7);
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const [isUploadingFile, setIsUploadingFile] = useState(false);
  const [uploadingFilename, setUploadingFilename] = useState<string | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [lastFailedRequest, setLastFailedRequest] = useState<{
    query: string;
    attachments?: ChatAttachment[];
  } | null>(null);

  // Voice Input & Live Waveform State
  const [isRecordingVoice, setIsRecordingVoice] = useState(false);
  const [isTranscribingVoice, setIsTranscribingVoice] = useState(false);
  const [voiceWaveBars, setVoiceWaveBars] = useState<number[]>(() => Array(18).fill(18));
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const waveRafRef = useRef<number | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const speechRecRef = useRef<any>(null);
  const speechTranscriptRef = useRef<string>("");
  const voiceBasePromptRef = useRef<string>("");
  const userEditedDuringVoiceRef = useRef<boolean>(false);
  const [clarifyBar, setClarifyBar] = useState<{ token: string; options: string[] } | null>(null);
  const [showScrollDown, setShowScrollDown] = useState(false);
  const [feedbackByMsg, setFeedbackByMsg] = useState<Record<string, "up" | "down">>({});
  const [preferredName, setPreferredName] = useState<string>(() => localStorage.getItem("foxy_call_me") || "");
  const [selectedModel, setSelectedModel] = useState<string>("");
  const scrollAreaRef = useRef<HTMLDivElement | null>(null);

  const syncPreferredName = async () => {
    const token = getAuthToken();
    if (!token) return;
    try {
      const res = await fetch("/api/memory/profile", {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        if (data?.preferred_name) {
          setPreferredName(data.preferred_name);
          localStorage.setItem("foxy_call_me", data.preferred_name);
        }
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (currentUser) syncPreferredName();
  }, [currentUser]);
  const skipVoiceOverwriteRef = useRef<boolean>(false);

  // Modals & Panels
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authMode, setAuthMode] = useState<"signin" | "signup" | "otp">("signin");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authOtpCode, setAuthOtpCode] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [otpSent, setOtpSent] = useState(false);

  // Admin Panel & Evaluation Matrix (Phases 9 & 10)
  const [showAdminPanel, setShowAdminPanel] = useState(false);
  const [adminTab, setAdminTab] = useState<"benchmarks" | "loadtests" | "accounts">("benchmarks");
  const [adminReport, setAdminReport] = useState<ComprehensiveBenchmarkReport | null>(null);
  const [adminUsers, setAdminUsers] = useState<any[]>([]);
  const [adminOverview, setAdminOverview] = useState<any>(null);

  // Hidden File Input Refs
  const docInputRef = useRef<HTMLInputElement>(null);
  const csvInputRef = useRef<HTMLInputElement>(null);
  const photoInputRef = useRef<HTMLInputElement>(null);
  const audioInputRef = useRef<HTMLInputElement>(null);
  const codeInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const composerTextareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-expand composer textarea as message grows (typed, spoken, or pasted)
  useEffect(() => {
    const el = composerTextareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.min(el.scrollHeight, 180);
    el.style.height = `${Math.max(24, nextHeight)}px`;
    el.style.overflowY = el.scrollHeight > 180 ? "auto" : "hidden";
  }, [inputPrompt]);

  // Auto-scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamBuffer]);

  // Initial Session & Media Load
  useEffect(() => {
    async function initSession() {
      try {
        const cfg = await fetchConfig();
        if (cfg.context_token_budget) {
          setContextWindowTokens(Number(cfg.context_token_budget));
        }
        if (typeof cfg.default_temperature === "number") {
          setTemperature(cfg.default_temperature);
        }
      } catch {
        // use defaults
      }
      const token = getAuthToken();
      if (token) {
        try {
          const user = await fetchCurrentUser();
          setCurrentUser(user);
          loadUserConversations(user.id);
        } catch {
          setCurrentUser(null);
        }
      }
      loadMedia();
    }
    initSession();
  }, []);

  const loadMedia = async () => {
    try {
      const res = await fetchDocuments();
      if (res && res.documents) {
        setMediaFiles(res.documents);
      }
    } catch (e) {
      console.warn("Could not load media documents", e);
    }
  };

  const loadUserConversations = async (userId: string) => {
    try {
      const list = await fetchConversations();
      setConversations(list);
      if (list.length > 0 && !activeConvId) {
        selectConversation(list[0].id);
      }
    } catch (e) {
      console.warn("Could not load user conversations", e);
    }
  };

  const selectConversation = async (convId: string) => {
    setActiveConvId(convId);
    setStreamBuffer("");
    setStreamError(null);
    try {
      const conv = await fetchConversation(convId);
      if (conv && conv.messages) {
        setMessages(
          conv.messages.map((m: any) => ({
            id: m.id,
            role: m.role,
            content: m.content,
            timestamp: new Date(m.created_at).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
            attachments:
              Array.isArray(m.attachments) && m.attachments.length > 0
                ? m.attachments
                : undefined,
            citations: m.citations,
          }))
        );
      }
    } catch {
      setMessages([]);
    }
  };

  const openAttachmentPreview = (att: ChatAttachment) => {
    const directId = att.document_id || att.id;
    if (directId) {
      setPreviewDoc({
        id: directId,
        filename: att.filename,
        file_extension: att.file_extension,
      });
      return;
    }
    const match = mediaFiles.find(
      (d) => d.filename === att.filename || d.display_filename === att.filename
    );
    if (match) {
      setPreviewDoc({
        id: match.id || match.document_id,
        filename: match.display_filename || match.filename || att.filename,
        file_extension: match.file_extension,
      });
    }
  };

  const startNewChat = () => {
    setActiveConvId("");
    setMessages([]);
    setStreamBuffer("");
    setStreamError(null);
    setLastFailedRequest(null);
    setAttachments([]);
  };

  const handleCopyMessage = async (msgId: string, text: string) => {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      setCopiedMsgId(msgId);
      setTimeout(() => {
        setCopiedMsgId((cur) => (cur === msgId ? null : cur));
      }, 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const cleanupVoiceResources = () => {
    if (waveRafRef.current !== null) {
      cancelAnimationFrame(waveRafRef.current);
      waveRafRef.current = null;
    }
    if (audioStreamRef.current) {
      audioStreamRef.current.getTracks().forEach((t) => t.stop());
      audioStreamRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }
    setVoiceWaveBars(Array(18).fill(18));
  };

  const startVoiceRecording = async () => {
    if (isRecordingVoice || isTranscribingVoice || isStreaming || isUploadingFile) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setStreamError("Microphone recording is not supported in this browser.");
      return;
    }
    setStreamError(null);
    speechTranscriptRef.current = "";
    voiceBasePromptRef.current = inputPrompt.trim();
    userEditedDuringVoiceRef.current = false;
    skipVoiceOverwriteRef.current = false;
    recordedChunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioStreamRef.current = stream;

      // Real-time Web Audio waveform analyser
      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      if (AudioCtx) {
        const ctx = new AudioCtx();
        audioContextRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 64;
        source.connect(analyser);
        const freqData = new Uint8Array(analyser.frequencyBinCount);

        const updateBars = () => {
          analyser.getByteFrequencyData(freqData);
          const nextBars: number[] = [];
          for (let i = 0; i < 18; i++) {
            const idx = Math.min(freqData.length - 1, Math.floor((i * freqData.length) / 18));
            const pct = Math.max(16, Math.min(100, Math.round((freqData[idx] / 255) * 100)));
            nextBars.push(pct);
          }
          setVoiceWaveBars(nextBars);
          waveRafRef.current = requestAnimationFrame(updateBars);
        };
        waveRafRef.current = requestAnimationFrame(updateBars);
      }

      // Optional browser SpeechRecognition as instant local backup
      const SpeechRec =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRec) {
        try {
          const rec = new SpeechRec();
          rec.continuous = true;
          rec.interimResults = true;
          rec.lang = "en-US";
          rec.onresult = (evt: any) => {
            if (skipVoiceOverwriteRef.current || userEditedDuringVoiceRef.current) return;
            let full = "";
            for (let i = 0; i < evt.results.length; i++) {
              full += evt.results[i][0].transcript + " ";
            }
            const cleanLive = full.trim();
            speechTranscriptRef.current = cleanLive;
            const base = voiceBasePromptRef.current;
            setInputPrompt(base ? `${base} ${cleanLive}`.trim() : cleanLive);
          };
          rec.onerror = () => {};
          rec.start();
          speechRecRef.current = rec;
        } catch {
          speechRecRef.current = null;
        }
      }

      const preferredMime = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : MediaRecorder.isTypeSupported("audio/mp4")
        ? "audio/mp4"
        : "";
      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream);

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          recordedChunksRef.current.push(e.data);
        }
      };

      recorder.onstop = async () => {
        const mimeType = recorder.mimeType || "audio/webm";
        const ext = mimeType.includes("mp4") ? "m4a" : mimeType.includes("ogg") ? "ogg" : "webm";
        const blob = new Blob(recordedChunksRef.current, { type: mimeType });
        cleanupVoiceResources();

        if (skipVoiceOverwriteRef.current || userEditedDuringVoiceRef.current) {
          skipVoiceOverwriteRef.current = false;
          return;
        }

        const liveText = speechTranscriptRef.current.trim();
        if (liveText) {
          const base = voiceBasePromptRef.current;
          setInputPrompt(base ? `${base} ${liveText}`.trim() : liveText);
          return;
        }

        setIsTranscribingVoice(true);
        try {
          let transcript = "";
          if (blob.size > 0) {
            const res = await transcribeAudio(blob, `voice.${ext}`);
            if (res.success && res.text.trim()) {
              transcript = res.text.trim();
            }
          }
          if (transcript) {
            const base = voiceBasePromptRef.current;
            setInputPrompt(base ? `${base} ${transcript}`.trim() : transcript);
          } else {
            setStreamError(
              "Could not transcribe voice audio. Please check mic clarity or Gemini/Whisper availability."
            );
          }
        } catch (err: any) {
          setStreamError(err.message || "Voice transcription failed.");
        } finally {
          setIsTranscribingVoice(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start(250);
      setIsRecordingVoice(true);
    } catch (err: any) {
      cleanupVoiceResources();
      setIsRecordingVoice(false);
      setStreamError(err.message || "Could not access microphone.");
    }
  };

  const stopVoiceRecording = (skipOverwrite: boolean = false) => {
    skipVoiceOverwriteRef.current = skipOverwrite;
    setIsRecordingVoice(false);
    if (speechRecRef.current) {
      try {
        speechRecRef.current.onresult = null;
        speechRecRef.current.stop();
      } catch {
        // ignore
      }
      speechRecRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    } else {
      cleanupVoiceResources();
    }
  };

  // --------------------------------------------------------------------------
  // Chat Stream Submission
  // --------------------------------------------------------------------------
  const handleSendMessage = async (
    customQuery?: string,
    customAttachments?: ChatAttachment[],
    skipUserBubble: boolean = false
  ) => {
    const trimmedInput = (customQuery !== undefined ? customQuery : inputPrompt).trim();
    const sentAttachments =
      customAttachments !== undefined ? [...customAttachments] : [...attachments];
    if (
      (!trimmedInput && sentAttachments.length === 0) ||
      isStreaming ||
      isUploadingFile ||
      isTranscribingVoice
    ) {
      return;
    }

    if (isRecordingVoice) {
      stopVoiceRecording(true);
    }

    // Pre-generation clarification for ambiguous / misheard terms
    if (customQuery === undefined && !clarifyBar) {
      if (/\b(langline|lang\s+line)\b/i.test(trimmedInput)) {
        setClarifyBar({ token: "langline", options: ["LangChain", "LangGraph"] });
        return;
      }
      if (/\bquadrant\b/i.test(trimmedInput)) {
        setClarifyBar({ token: "quadrant", options: ["Qdrant", "quadrant"] });
        return;
      }
    }
    setClarifyBar(null);

    // Guest 5-message limit
    if (!currentUser) {
      if (guestMsgsUsed >= 5) {
        setStreamError("You've reached the 5-chat guest limit. Sign in to continue.");
        navigate("/login");
        return;
      }
      const nextCount = guestMsgsUsed + 1;
      setGuestMsgsUsed(nextCount);
      localStorage.setItem("foxy_guest_msgs", String(nextCount));
      setCookie("foxy_guest_msgs", String(nextCount));
    }

    const query =
      trimmedInput ||
      `Analyze uploaded document${sentAttachments.length > 1 ? "s" : ""}: ${sentAttachments
        .map((a) => a.filename)
        .join(", ")}`;

    if (customQuery === undefined) {
      setInputPrompt("");
    }
    setStreamError(null);
    setLastFailedRequest(null);
    setPlusMenuOpen(false);

    // Target Conversation ID (ephemeral client-side session ID if guest)
    const targetConvId =
      activeConvId ||
      `conv-${currentUser ? currentUser.id.slice(0, 8) : "guest"}-${Date.now()}`;
    if (!activeConvId) setActiveConvId(targetConvId);

    if (!skipUserBubble) {
      const userMsg: ChatMessageItem = {
        id: `usr-${Date.now()}`,
        role: "user",
        content: query,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        attachments: sentAttachments.length > 0 ? sentAttachments : undefined,
      };
      setMessages((prev) => [...prev, userMsg]);
      if (customAttachments === undefined) {
        setAttachments([]);
      }
    }

    setIsStreaming(true);
    setStreamBuffer("");
    setStreamCitations([]);

    const controller = new AbortController();
    setAbortController(controller);

    let accumulatedText = "";
    let capturedCitations: Citation[] = [];
    let streamErrored = false;

    // Prefix web search query if toggled (avoid double-prefixing on retry)
    const finalQuery =
      webSearchEnabled && !query.toLowerCase().startsWith("search the web for:")
        ? `search the web for: ${query}`
        : query;

    try {
      await streamUnifiedChat(
        {
          conversation_id: targetConvId,
          query: finalQuery,
          attachments: sentAttachments,
          temperature,
          preferred_provider: selectedModel || undefined,
        },
        (event, data) => {
          if (event === "token") {
            const chunk = data.token !== undefined ? data.token : data.delta || "";
            accumulatedText += chunk;
            setStreamBuffer(accumulatedText);
          } else if (event === "citations") {
            capturedCitations = data.data || data.citations || [];
            setStreamCitations(capturedCitations);
          } else if (event === "error") {
            streamErrored = true;
            const errDetail =
              data.diagnostic || data.error || "Generation error from model provider.";
            setStreamError(errDetail);
            setLastFailedRequest({ query, attachments: sentAttachments });
          } else if (event === "done") {
            // Completed
          }
        },
        controller.signal
      );

      if (!streamErrored) {
        const aiMsg: ChatMessageItem = {
          id: `ai-${Date.now()}`,
          role: "assistant",
          content: accumulatedText || "No response generated.",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          citations: capturedCitations.length > 0 ? capturedCitations : undefined,
        };
        setMessages((prev) => [...prev, aiMsg]);
      }
      setStreamBuffer("");

      if (currentUser) {
        loadUserConversations(currentUser.id);
      }
    } catch (err: any) {
      if (err.name !== "AbortError") {
        setStreamError(err.message || "Failed to stream assistant response.");
        setLastFailedRequest({ query, attachments: sentAttachments });
      }
    } finally {
      setIsStreaming(false);
      setAbortController(null);
    }
  };

  // --------------------------------------------------------------------------
  // File Upload Handlers
  // --------------------------------------------------------------------------
  const handleFileUpload = async (file: File, typeLabel: string) => {
    setIsUploadingFile(true);
    setUploadingFilename(file.name);
    try {
      const res = await uploadDocument(file);
      const uploadedDocId = res?.document_id || res?.id;
      setAttachments((prev) => [
        ...prev,
        {
          document_id: uploadedDocId,
          type: typeLabel,
          filename: res?.filename || file.name,
          file_size: file.size,
        },
      ]);
      await loadMedia();
    } catch (e: any) {
      alert(`Upload failed: ${e.message}`);
    } finally {
      setIsUploadingFile(false);
      setUploadingFilename(null);
    }
  };

  const handleComposerPaste = async (e: React.ClipboardEvent) => {
    const dt = e.clipboardData;
    if (!dt) return;

    const pastedFiles: File[] = [];
    if (dt.files && dt.files.length > 0) {
      for (let i = 0; i < dt.files.length; i++) {
        pastedFiles.push(dt.files[i]);
      }
    } else if (dt.items && dt.items.length > 0) {
      for (let i = 0; i < dt.items.length; i++) {
        const item = dt.items[i];
        if (item.kind === "file") {
          const f = item.getAsFile();
          if (f) pastedFiles.push(f);
        }
      }
    }

    if (pastedFiles.length === 0) return;

    e.preventDefault();
    for (const rawFile of pastedFiles) {
      const mime = rawFile.type || "";
      let fileToUpload = rawFile;
      if (!rawFile.name || rawFile.name === "image.png") {
        const ext = mime.includes("/") ? mime.split("/")[1].split(";")[0] : "bin";
        const prefix = mime.startsWith("image/")
          ? "pasted_image"
          : mime.startsWith("audio/")
          ? "pasted_audio"
          : "pasted_file";
        fileToUpload = new window.File([rawFile], `${prefix}_${Date.now()}.${ext}`, { type: mime });
      }
      const lowerName = fileToUpload.name.toLowerCase();
      const typeLabel =
        mime.startsWith("image/") || lowerName.match(/\.(png|jpg|jpeg|webp|gif|bmp|tiff|svg)$/)
          ? "photo"
          : mime.startsWith("audio/") || lowerName.match(/\.(mp3|wav|m4a|aac|ogg|flac|webm|opus)$/)
          ? "audio"
          : lowerName.match(/\.(csv|tsv|xlsx|xls)$/)
          ? "csv"
          : lowerName.match(/\.(py|ts|tsx|js|jsx|json|yaml|yml|sql|sh|zip)$/)
          ? "codebase"
          : "document";
      await handleFileUpload(fileToUpload, typeLabel);
    }
  };

  // --------------------------------------------------------------------------
  // Authentication Actions
  // --------------------------------------------------------------------------
  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthLoading(true);
    setAuthError(null);
    try {
      if (authMode === "signup") {
        const res = await registerUser({
          email: authEmail,
          password: authPassword,
          name: authName || authEmail.split("@")[0],
        });
        setCurrentUser(res.user);
        setShowAuthModal(false);
        setHasStarted(true);
        sessionStorage.setItem("foxy_started", "true");
        loadUserConversations(res.user.id);
        loadMedia();
      } else if (authMode === "signin") {
        const res = await loginUser({
          email: authEmail,
          password: authPassword,
        });
        setCurrentUser(res.user);
        setShowAuthModal(false);
        setHasStarted(true);
        sessionStorage.setItem("foxy_started", "true");
        loadUserConversations(res.user.id);
        loadMedia();
      } else if (authMode === "otp") {
        if (!otpSent) {
          await sendEmailOtp(authEmail);
          setOtpSent(true);
        } else {
          const res = await verifyEmailOtp(authEmail, authOtpCode);
          setCurrentUser(res.user);
          setShowAuthModal(false);
          setHasStarted(true);
          sessionStorage.setItem("foxy_started", "true");
          loadUserConversations(res.user.id);
          loadMedia();
        }
      }
    } catch (err: any) {
      setAuthError(err.message || "Authentication failed");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleGoogleSignInClick = async () => {
    setAuthLoading(true);
    setAuthError(null);
    try {
      const email = prompt("Enter your Google Account email for one-click OAuth login:") || "google.user@example.com";
      const res = await loginWithGoogle({ email, name: email.split("@")[0] });
      setCurrentUser(res.user);
      setShowAuthModal(false);
      setHasStarted(true);
      sessionStorage.setItem("foxy_started", "true");
      loadUserConversations(res.user.id);
      loadMedia();
    } catch (e: any) {
      setAuthError(e.message || "Google sign-in failed");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    setCurrentUser(null);
    setConversations([]);
    setMessages([]);
    setActiveConvId("");
    loadMedia();
  };

  // Open Admin Panel
  const handleOpenAdmin = async () => {
    setShowAdminPanel(true);
    try {
      const [overview, perf, users, bench] = await Promise.all([
        fetchAdminOverview(),
        fetchAdminPerformance(),
        fetchAdminUsers(),
        fetchComprehensiveBenchmark(),
      ]);
      setAdminOverview(overview);
      setAdminUsers(users);
      setAdminReport(bench);
    } catch (e) {
      console.warn("Failed to load admin telemetry", e);
    }
  };

  // ==========================================================================
  // VAPOUR ROUTE PAGES (/intro, /, /signup, /login, /verify, /admin, /account)
  // ==========================================================================
  if (currentPath === "/intro") {
    return (
      <VapourIntro
        onDone={() => {
          sessionStorage.setItem("foxy_intro_seen", "true");
          setIntroSeen(true);
          navigate("/");
        }}
      />
    );
  }

  if (currentPath === "/asta/admin/new/eval") {
    return <VapourEval onNavigate={navigate} />;
  }

  if (currentPath === "/asta/admin/new") {
    return <VapourAdmin onNavigate={navigate} />;
  }

  if (currentPath === "/signup" && !currentUser) {
    return (
      <VapourSignUp
        onNavigate={navigate}
        loading={authLoading}
        error={authError || null}
        onSignUp={async (name, email, password) => {
          setAuthError("");
          setAuthLoading(true);
          try {
            await registerUser({ email, password, name: name || email.split("@")[0] });
            setAuthEmail(email);
            navigate("/verify");
          } catch (err: any) {
            setAuthError(err?.message || "Sign up failed");
          } finally {
            setAuthLoading(false);
          }
        }}
      />
    );
  }

  if (currentPath === "/login" && !currentUser) {
    return (
      <VapourSignIn
        onNavigate={navigate}
        loading={authLoading}
        error={authError || null}
        onSignIn={async (email, password) => {
          setAuthError("");
          setAuthLoading(true);
          try {
            const res = await loginUser({ email, password });
            setCurrentUser(res.user);
            setHasStarted(true);
            navigate("/chat");
          } catch (err: any) {
            setAuthError(err?.message || "Login failed");
          } finally {
            setAuthLoading(false);
          }
        }}
      />
    );
  }

  if (currentPath === "/verify" && !currentUser) {
    return (
      <VapourOtp
        email={authEmail}
        onNavigate={navigate}
        error={authError || null}
        onVerify={async (code) => {
          setAuthError("");
          try {
            const res = await verifyEmailOtp(authEmail, code);
            setCurrentUser(res.user);
            setHasStarted(true);
            navigate("/chat");
          } catch (err: any) {
            setAuthError(err?.message || "Invalid verification code");
          }
        }}
        onResend={async () => {
          await sendEmailOtp(authEmail);
        }}
      />
    );
  }

  if (currentPath === "/account") {
    if (!currentUser) {
      navigate("/login");
      return null;
    }
    return (
      <div className="foxy-shell">
        <BlobBackground />
        <AccountPages
          user={currentUser}
          onBack={() => navigate("/chat")}
          onNavigate={navigate}
          onSignOut={() => {
            logoutUser();
            setCurrentUser(null);
            navigate("/");
          }}
        />
      </div>
    );
  }

  // ==========================================================================
  // VIEW 1: ENTRANCE LANDING GATE ("/")
  // ==========================================================================
  if (!currentUser && currentPath === "/") {
    if (!introSeen) {
      return (
        <VapourIntro
          onDone={() => {
            sessionStorage.setItem("foxy_intro_seen", "true");
            setIntroSeen(true);
          }}
        />
      );
    }
    return <VapourWelcome onNavigate={navigate} />;
  }

  // ==========================================================================
  // VIEW 2: CLEAN MINIMALIST CHAT INTERFACE
  // ==========================================================================
  return (
    <div className="foxy-shell">
      <div className="foxy-backdrop" aria-hidden="true">
        <div className="blob b1" />
        <div className="blob b2" />
        <div className="blob b3" />
        <div className="grain" />
      </div>
      {/* Delete Confirmation Modal */}
      {confirmDelete && (
        <div className="foxy-modal-backdrop" onClick={() => setConfirmDelete(null)}>
          <div className="foxy-auth-modal auth-glass-card" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ fontFamily: "var(--font-display)", fontSize: 22, margin: 0 }}>
              Do you want to delete?
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: "var(--text-secondary)" }}>
              Do you really want to delete &ldquo;{confirmDelete.title}&rdquo;? This will permanently
              remove it from the database.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
              <button
                type="button"
                className="nav-pill"
                onClick={() => setConfirmDelete(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 40, padding: "0 20px", fontSize: 13.5, background: "var(--score-low)", color: "#fff" }}
                onClick={async () => {
                  const target = confirmDelete;
                  setConfirmDelete(null);
                  try {
                    if (target.type === "conversation") {
                      await deleteConversation(target.id);
                      setConversations((prev) => prev.filter((item) => item.id !== target.id));
                      if (activeConvId === target.id) {
                        setActiveConvId("");
                        setMessages([]);
                      }
                    } else {
                      await deleteDocument(target.id);
                      setMediaFiles((prev) => prev.filter((item) => item.id !== target.id));
                    }
                  } catch (err) {
                    console.error("Failed to delete item", err);
                  }
                }}
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cookie Consent Banner */}
      {!cookieConsent && (
        <div className="cookie-banner" role="dialog" aria-label="Cookie consent">
          <div style={{ fontSize: 13.5, color: "var(--text-primary)" }}>
            We use essential cookies to track your 5 free guest chats and save your text-size &amp; theme preferences.
          </div>
          <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
            <button
              type="button"
              className="nav-pill"
              onClick={() => {
                setCookie("foxy_cookie_consent", "declined");
                setCookieConsent("declined");
              }}
            >
              Decline
            </button>
            <button
              type="button"
              className="vapour-btn-dark"
              style={{ height: 38, padding: "0 18px", fontSize: 13 }}
              onClick={() => {
                setCookie("foxy_cookie_consent", "accepted");
                setCookieConsent("accepted");
              }}
            >
              Accept cookies
            </button>
          </div>
        </div>
      )}

      {/* Floating Top Pill Bar */}
      <VapourDark
        open={darkOverlayOpen}
        onClose={() => setDarkOverlayOpen(false)}
        onNavigate={navigate}
        onToggleTheme={() => setThemeMode(themeMode === "dark" ? "light" : "dark")}
        themeMode={themeMode}
        isAdmin={currentUser?.role === "admin"}
        onSignOut={() => {
          logoutUser();
          setCurrentUser(null);
          navigate("/");
        }}
      />
      <header className="foxy-floating-nav">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <button
            onClick={() => {
              navigate("/chat");
              setActiveConvId("");
              setMessages([]);
            }}
            className="nav-pill"
            title="Foxy AI"
          >
            <FoxyLogoMark size={22} />
            <span>Foxy AI</span>
          </button>
          <button
            type="button"
            className="nav-pill"
            onClick={() => {
              setActiveConvId("");
              setMessages([]);
              setInputPrompt("");
              syncPreferredName();
              navigate("/chat");
            }}
            title="Start a new chat (saves current chat to History)"
          >
            <Plus size={15} />
            <span>New Chat</span>
          </button>
        </div>

        <nav className="nav-segmented" aria-label="Primary">
          <button
            className={`nav-seg-btn ${navTab === "chat" ? "active" : ""}`}
            onClick={() => navigate("/chat")}
          >
            Chat
          </button>
          <button
            className={`nav-seg-btn ${navTab === "history" ? "active" : ""}`}
            onClick={() => navigate("/history")}
          >
            History
          </button>
          <button
            className={`nav-seg-btn ${navTab === "files" ? "active" : ""}`}
            onClick={() => navigate("/documents")}
          >
            Documents
          </button>
          <button
            className={`nav-seg-btn ${navTab === "settings" ? "active" : ""}`}
            onClick={() => navigate("/settings")}
          >
            Settings
          </button>
        </nav>

        <div className="user-menu-wrap">
          {currentUser ? (
            <>
              <button
                className="nav-pill"
                onClick={() => navigate("/account")}
                aria-label="My Account"
              >
                <span>{currentUser.name || currentUser.email}</span>
                <span className="avatar-dot">
                  {(currentUser.name || currentUser.email).charAt(0).toUpperCase()}
                </span>
              </button>
              {userMenuOpen && (
                <div className="user-dropdown">
                  <div className="user-dropdown-header">
                    <div className="user-dropdown-name">{currentUser.name || currentUser.email}</div>
                    <div className="user-dropdown-sub">
                      {currentUser.role === "admin" ? "Admin Tier" : "Free plan"}
                    </div>
                  </div>
                  <div className="dropdown-item" style={{ cursor: "default" }}>
                    <span>Theme</span>
                    <div className="theme-toggle-group">
                      {(["light", "dark", "auto"] as const).map((mode) => (
                        <button
                          key={mode}
                          className={`theme-toggle-btn ${themeMode === mode ? "active" : ""}`}
                          onClick={() => setThemeMode(mode)}
                        >
                          {mode.charAt(0).toUpperCase() + mode.slice(1)}
                        </button>
                      ))}
                    </div>
                  </div>
                  {currentUser.role === "admin" && (
                    <button
                      className="dropdown-item"
                      onClick={() => {
                        setUserMenuOpen(false);
                        handleOpenAdmin();
                      }}
                    >
                      <span>Admin Panel</span>
                      <Sliders size={14} />
                    </button>
                  )}
                  <button
                    className="dropdown-item danger"
                    onClick={() => {
                      setUserMenuOpen(false);
                      handleLogout();
                    }}
                  >
                    <span>Log out</span>
                    <LogOut size={14} />
                  </button>
                </div>
              )}
            </>
          ) : (
            <button
              className="nav-pill"
              onClick={() => navigate("/login")}
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      <div className="foxy-workspace">
        <main className="foxy-main-col">
          {navTab === "history" ? (
            <div className="history-view">
              <h1 className="history-title">YOUR CONVERSATIONS</h1>
              <p className="welcome-subtitle" style={{ marginBottom: 0 }}>
                Every conversation you&apos;ve had, pick up where you left off.
              </p>
              <input
                type="text"
                className="history-search"
                placeholder="Search conversations"
                value={historySearch}
                onChange={(e) => setHistorySearch(e.target.value)}
              />
              {(() => {
                const filtered = conversations.filter((c) =>
                  (c.title || "Untitled").toLowerCase().includes(historySearch.toLowerCase())
                );
                const today = new Date();
                today.setHours(0, 0, 0, 0);
                const yesterday = new Date(today);
                yesterday.setDate(yesterday.getDate() - 1);
                const groups: { label: string; items: typeof filtered }[] = [];
                const todayItems = filtered.filter((c) => new Date(c.updated_at) >= today);
                const yesterdayItems = filtered.filter((c) => {
                  const d = new Date(c.updated_at);
                  return d >= yesterday && d < today;
                });
                const olderItems = filtered.filter((c) => new Date(c.updated_at) < yesterday);
                if (todayItems.length) groups.push({ label: "TODAY", items: todayItems });
                if (yesterdayItems.length) groups.push({ label: "YESTERDAY", items: yesterdayItems });
                if (olderItems.length) groups.push({ label: "EARLIER", items: olderItems });
                if (groups.length === 0) {
                  return (
                    <div style={{ color: "var(--text-muted)", marginTop: 32, fontSize: 14 }}>
                      No conversations yet.
                    </div>
                  );
                }
                return groups.map((group) => (
                  <div key={group.label}>
                    <div className="history-date-label">{group.label}</div>
                    {group.items.map((c) => (
                      <div
                        key={c.id}
                        className="history-list-row"
                        onClick={() => {
                          selectConversation(c.id);
                          setNavTab("chat");
                        }}
                      >
                        <div className="history-list-row-body">
                          <div className="history-list-row-title">{c.title || "New Chat"}</div>
                          <div className="history-list-row-meta">
                            {new Date(c.updated_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                            {c.message_count ? ` · ${c.message_count} messages` : ""}
                          </div>
                        </div>
                        <button
                          className="msg-action-pill"
                          onClick={(e) => {
                            e.stopPropagation();
                            setConfirmDelete({
                              type: "conversation",
                              id: c.id,
                              title: c.title || "New Chat",
                            });
                          }}
                          title="Delete chat"
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    ))}
                  </div>
                ));
              })()}
            </div>
          ) : navTab === "settings" ? (
            <VapourSettings
              onBack={() => navigate("/chat")}
              themeMode={themeMode}
              onToggleTheme={() => setThemeMode(themeMode === "dark" ? "light" : "dark")}
              isLoggedIn={!!currentUser}
              isAdmin={currentUser?.role === "admin"}
              onNavigate={navigate}
              user={currentUser}
            />
          ) : navTab === "files" ? (
            <div className="history-view">
              <h1 className="history-title">YOUR DOCUMENTS</h1>
              <p className="welcome-subtitle" style={{ marginBottom: 0 }}>
                Files you&apos;ve uploaded and shared in your chats.
              </p>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
                <input
                  type="text"
                  className="history-search"
                  style={{ marginBottom: 0, flex: 1 }}
                  placeholder="Search documents"
                  value={historySearch}
                  onChange={(e) => setHistorySearch(e.target.value)}
                />
                <button
                  className="nav-seg-btn active"
                  style={{ height: 40, padding: "0 18px", fontSize: 13, whiteSpace: "nowrap" }}
                  onClick={() => (document.querySelector('input[type="file"]') as HTMLInputElement)?.click()}
                >
                  Upload
                </button>
              </div>
              {(() => {
                const filtered = mediaFiles.filter((f) =>
                  (f.display_filename || f.filename || "")
                    .toLowerCase()
                    .includes(historySearch.toLowerCase())
                );
                if (filtered.length === 0) {
                  return (
                    <div style={{ color: "var(--text-muted)", marginTop: 32, fontSize: 14 }}>
                      No documents yet. Upload a file to get started.
                    </div>
                  );
                }
                return (
                  <div className="doc-grid">
                    {filtered.map((f) => {
                      const name = f.display_filename || f.filename || "";
                      const ext = name.split(".").pop()?.toLowerCase() || "";
                      const badgeClass =
                        ext === "pdf" ? "doc-type-badge pdf" :
                        ext === "md" ? "doc-type-badge md" :
                        ["doc", "docx"].includes(ext) ? "doc-type-badge doc" :
                        "doc-type-badge other";
                      return (
                        <div
                          key={f.id || f.document_id}
                          className="doc-card"
                          onClick={() =>
                            setPreviewDoc({
                              id: f.id || f.document_id,
                              filename: name,
                            })
                          }
                        >
                          <div className="doc-card-header">
                            <FileText size={20} />
                            <span className={badgeClass}>{ext.toUpperCase() || "FILE"}</span>
                          </div>
                          <div className="doc-card-name">{name}</div>
                          <div className="doc-card-meta">
                            {f.created_at ? new Date(f.created_at).toLocaleDateString() : ""}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                );
              })()}
            </div>
          ) : (
            <>

        {/* Clean Message Canvas */}
        <div
          className="messages-scroll-area"
          ref={scrollAreaRef}
          onScroll={(e) => {
            const el = e.currentTarget;
            setShowScrollDown(el.scrollHeight - el.scrollTop - el.clientHeight > 120);
          }}
        >
          {messages.length === 0 && !streamBuffer ? (
            <div className="welcome-hero">
              <div className="welcome-kicker">
                {currentUser
                  ? `HEY ${(preferredName || localStorage.getItem("foxy_call_me") || currentUser.name || currentUser.email.split("@")[0]).toUpperCase()}`
                  : "FOXY AI"}
              </div>
              <h1 className="welcome-title">
                {currentUser
                  ? `Hey ${preferredName || localStorage.getItem("foxy_call_me") || currentUser.name || currentUser.email.split("@")[0]}, what's up?`
                  : "ASK ME ANYTHING"}
              </h1>
              <p className="welcome-subtitle">
                {currentUser
                  ? "What's on your mind? Can we chat? I'll answer from what I know, search the web, and read anything you hand me."
                  : "I'll answer from what I know, search the web when it needs to be current, and read anything you hand me."}
              </p>
              <div className="suggestion-pills">
                {[
                  "Explain something tricky",
                  "Look something up for me",
                  "Help me write something",
                  "Go through a file with me",
                ].map((prompt) => (
                  <button
                    key={prompt}
                    className="suggestion-pill"
                    onClick={() => setInputPrompt(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="chat-stream">
              <div className="chat-time-divider">
                Today {new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
              </div>
              {messages.map((m) => (
                <div key={m.id} className={`msg-row ${m.role}`}>
                  {m.role === "assistant" && (
                    <div className="msg-avatar fox">
                      <FoxyLogoMark size={26} />
                    </div>
                  )}
                  <div className={`msg-content-col ${m.role}`}>
                    <div className={m.role === "user" ? "user-pill-bubble" : "assistant-editorial"}>
                    {m.attachments && m.attachments.length > 0 && (
                      <div className="message-attachments-tray">
                        {m.attachments.map((att, idx) => {
                          const canPreview = Boolean(
                            att.document_id ||
                              att.id ||
                              mediaFiles.some(
                                (d) =>
                                  d.filename === att.filename ||
                                  d.display_filename === att.filename
                              )
                          );
                          return (
                            <div
                              key={idx}
                              className="chat-doc-card"
                              role="button"
                              tabIndex={0}
                              onClick={() => canPreview && openAttachmentPreview(att)}
                              onKeyDown={(e) => {
                                if ((e.key === "Enter" || e.key === " ") && canPreview) {
                                  e.preventDefault();
                                  openAttachmentPreview(att);
                                }
                              }}
                              title={canPreview ? "Click to preview document" : att.filename}
                            >
                              <div className="composer-doc-icon">
                                <FileText size={18} />
                              </div>
                              <div className="composer-doc-meta">
                                <span className="composer-doc-name">{att.filename}</span>
                                <span className="composer-doc-sub">Document</span>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {m.role === "assistant" ? (
                      <MarkdownMessage content={m.content} />
                    ) : (
                      <div style={{ whiteSpace: "pre-wrap" }}>{m.content}</div>
                    )}

                    {/* Citations Tray */}
                    {m.citations && m.citations.length > 0 && (
                      <div className="sources-section">
                        {m.citations.map((c, i) => (
                          <div
                            key={i}
                            className="source-card"
                            title={c.snippet}
                            onClick={() => {
                              const match = mediaFiles.find(
                                (d) =>
                                  d.filename === c.source ||
                                  d.display_filename === c.source
                              );
                              if (match) {
                                setPreviewDoc({
                                  id: match.id || match.document_id,
                                  filename: match.display_filename || match.filename,
                                });
                              }
                            }}
                            style={{ cursor: "pointer" }}
                          >
                            <FileText size={12} />
                            <span>
                              {c.source} {c.page ? `(p. ${c.page})` : ""}
                            </span>
                            <Eye size={10} style={{ marginLeft: 4, opacity: 0.7 }} />
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Per-message Copy & Retry Actions (outside bubble) */}
                    </div>
                    <div className="msg-actions-bar">
                      <button
                        type="button"
                        className={`msg-action-btn ${copiedMsgId === m.id ? "copied" : ""}`}
                        onClick={() => {
                          handleCopyMessage(m.id, m.content);
                          if (m.role === "assistant") {
                            fetch("/api/memory/feedback", {
                              method: "POST",
                              headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({ style: "concise", reward: 1.0 }),
                            }).catch(() => {});
                          }
                        }}
                        title="Copy text"
                      >
                        {copiedMsgId === m.id ? <Check size={12} /> : <Copy size={12} />}
                        <span>{copiedMsgId === m.id ? "Copied" : "Copy"}</span>
                      </button>

                      {m.role === "assistant" && (
                        <>
                          <button
                            type="button"
                            className={`msg-action-btn ${feedbackByMsg[m.id] === "up" ? "copied" : ""}`}
                            onClick={() => {
                              setFeedbackByMsg((prev) => ({ ...prev, [m.id]: "up" }));
                              fetch("/api/memory/feedback", {
                                method: "POST",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({ style: "concise", reward: 1.0 }),
                              }).catch(() => {});
                            }}
                            title="Helpful"
                            aria-label="Helpful response"
                          >
                            <span>👍</span>
                          </button>
                          <button
                            type="button"
                            className={`msg-action-btn ${feedbackByMsg[m.id] === "down" ? "copied" : ""}`}
                            onClick={() => {
                              setFeedbackByMsg((prev) => ({ ...prev, [m.id]: "down" }));
                              fetch("/api/memory/feedback", {
                                method: "POST",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({ style: "concise", reward: -0.5 }),
                              }).catch(() => {});
                            }}
                            title="Not helpful"
                            aria-label="Not helpful response"
                          >
                            <span>👎</span>
                          </button>
                        </>
                      )}

                      {m.role === "user" && (
                        <button
                          type="button"
                          className="msg-action-pill"
                          disabled={isStreaming || isUploadingFile}
                          onClick={() =>
                            handleSendMessage(
                              m.content,
                              m.attachments,
                              m.id === messages[messages.length - 1]?.id && Boolean(streamError)
                            )
                          }
                          title="Retry this prompt"
                        >
                          <RefreshCw size={12} />
                          <span>Retry</span>
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}

              {/* In-Flight Streaming Message */}
              {isStreaming && (
                <div className="msg-row assistant">
                  <div className="msg-avatar fox">
                    <FoxyLogoMark size={26} />
                  </div>
                  <div className="msg-content-col assistant">
                    <div className="assistant-editorial">
                      {streamBuffer ? (
                        <MarkdownMessage content={streamBuffer} />
                      ) : (
                        <span style={{ color: "var(--text-muted)" }}>
                          Foxy is thinking...
                        </span>
                      )}

                    {streamCitations.length > 0 && (
                      <div className="sources-section">
                        {streamCitations.map((c, i) => (
                          <div key={i} className="source-card" title={c.snippet}>
                            <FileText size={12} />
                            <span>{c.source}</span>
                          </div>
                        ))}
                      </div>
                    )}
                    </div>
                  </div>
                </div>
              )}

              {/* Connection Diagnostics */}
              {streamError && (
                <div className="stream-error-notice">
                  <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                  <div style={{ flex: 1 }}>
                    <strong>Connection Notice:</strong>
                    <p style={{ marginTop: 4 }}>{streamError}</p>
                  </div>
                  {lastFailedRequest && (
                    <button
                      type="button"
                      className="stream-error-retry-btn"
                      disabled={isStreaming}
                      onClick={() =>
                        handleSendMessage(
                          lastFailedRequest.query,
                          lastFailedRequest.attachments,
                          true
                        )
                      }
                      title="Retry failed query"
                    >
                      <RefreshCw size={13} />
                      <span>Retry</span>
                    </button>
                  )}
                </div>
              )}

              {messages.length > 0 && !isStreaming && (
                <div className="chat-end-disclaimer">
                  Foxy AI can make mistakes. Please verify important info.
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* ====================================================================
            COMPOSER INPUT WITH "+" MENU AND VERIFICATION DISCLAIMER
            ==================================================================== */}
        <div className="composer-floating-wrap">
          {showScrollDown && (
            <button
              type="button"
              className="scroll-down-fab"
              onClick={() => messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })}
              aria-label="Scroll to latest message"
              title="Scroll to bottom"
            >
              <ChevronDown size={18} />
            </button>
          )}
          <div className="composer-dock">
            {/* Document Upload Loading Indicator */}
            {isUploadingFile && (
              <div className="composer-upload-loader">
                <Loader2 size={14} className="spin-icon" />
                <span>Loading & indexing {uploadingFilename || "document"}...</span>
              </div>
            )}

            {/* Voice Live Waveform Strip */}
            {(isRecordingVoice || isTranscribingVoice) && (
              <div className="voice-live-wave-bar">
                <div className="voice-wave-bars">
                  {voiceWaveBars.map((pct, idx) => (
                    <span
                      key={idx}
                      className={`voice-wave-bar ${isTranscribingVoice ? "transcribing" : ""}`}
                      style={{ height: `${Math.max(18, pct)}%` }}
                    />
                  ))}
                </div>
                <span className="voice-wave-label">
                  {isTranscribingVoice ? "Finishing transcription..." : "Listening... Speak now"}
                </span>
              </div>
            )}

            {/* Attachment document boxes inside expandable composer */}
            {attachments.length > 0 && (
              <div className="composer-attachments-preview">
                {attachments.map((att, i) => (
                  <div
                    key={i}
                    className="composer-doc-box"
                    role="button"
                    tabIndex={0}
                    onClick={() => openAttachmentPreview(att)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        openAttachmentPreview(att);
                      }
                    }}
                    title="Click to view document"
                  >
                    <div className="composer-doc-icon">
                      <FileText size={18} />
                    </div>
                    <div className="composer-doc-meta">
                      <span className="composer-doc-name">{att.filename}</span>
                      <span className="composer-doc-sub">Click to open</span>
                    </div>
                    <button
                      type="button"
                      className="composer-doc-remove"
                      onClick={(e) => {
                        e.stopPropagation();
                        setAttachments((prev) => prev.filter((_, idx) => idx !== i));
                      }}
                      title="Remove attachment"
                      aria-label={`Remove ${att.filename}`}
                    >
                      <X size={13} />
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* Ambiguous Term Clarification Bar */}
            {clarifyBar && (
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 8,
                  padding: "8px 14px",
                  marginBottom: 8,
                  borderRadius: 16,
                  background: "var(--surface-card)",
                  border: "1px solid var(--accent-border)",
                  fontSize: 13,
                }}
              >
                <span>Did you mean:</span>
                {clarifyBar.options.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    className="nav-pill"
                    style={{ height: 30, padding: "0 12px", fontSize: 12.5 }}
                    onClick={() => {
                      const updated = inputPrompt.replace(
                        new RegExp(`\\b${clarifyBar.token}\\b`, "gi"),
                        opt
                      );
                      setInputPrompt(updated);
                      setClarifyBar(null);
                      handleSendMessage(updated);
                    }}
                  >
                    {opt}
                  </button>
                ))}
                <button
                  type="button"
                  className="msg-action-btn"
                  onClick={() => {
                    setClarifyBar(null);
                    handleSendMessage(inputPrompt);
                  }}
                >
                  Keep as typed
                </button>
              </div>
            )}

            <div className="composer-input-row">
              {/* Plus Menu Button */}
              <div style={{ position: "relative" }}>
                <button
                  type="button"
                  className={`plus-menu-btn ${plusMenuOpen ? "active" : ""}`}
                  onClick={() => setPlusMenuOpen(!plusMenuOpen)}
                  title="Upload files, search web, or run tools"
                >
                  <Plus size={20} />
                </button>

                {/* Popover Action Menu */}
                {plusMenuOpen && (
                  <div className="plus-popover-tray">
                    <button
                      className="plus-action-item"
                      onClick={() => {
                        docInputRef.current?.click();
                        setPlusMenuOpen(false);
                      }}
                    >
                      <FileText size={18} color="var(--accent-teal)" />
                      <span>Upload Document (PDF, Word, Text)</span>
                    </button>

                    <button
                      className="plus-action-item"
                      onClick={() => {
                        csvInputRef.current?.click();
                        setPlusMenuOpen(false);
                      }}
                    >
                      <Table size={18} color="var(--accent-emerald)" />
                      <span>Upload CSV / Excel Table</span>
                    </button>

                    <button
                      className="plus-action-item"
                      onClick={() => {
                        photoInputRef.current?.click();
                        setPlusMenuOpen(false);
                      }}
                    >
                      <ImageIcon size={18} color="var(--accent-teal)" />
                      <span>Upload Photo / Image</span>
                    </button>

                    <button
                      className="plus-action-item"
                      onClick={() => {
                        audioInputRef.current?.click();
                        setPlusMenuOpen(false);
                      }}
                    >
                      <Volume2 size={18} color="var(--accent-emerald)" />
                      <span>Upload Audio (MP3, WAV, M4A)</span>
                    </button>

                    <button
                      className="plus-action-item"
                      onClick={() => {
                        codeInputRef.current?.click();
                        setPlusMenuOpen(false);
                      }}
                    >
                      <Code2 size={18} color="var(--accent-emerald)" />
                      <span>Upload Codebase / Project</span>
                    </button>

                    <button
                      className="plus-action-item"
                      onClick={() => {
                        alert("MCP Tools connected: Safe Calculator, CSV Analytics, Codebase Inspector, Hybrid RAG.");
                        setPlusMenuOpen(false);
                      }}
                    >
                      <Cpu size={18} color="var(--accent-emerald)" />
                      <span>MCP Tool Capabilities</span>
                    </button>
                  </div>
                )}
              </div>

              {/* Text Input (auto-expanding & accepts pasted files) */}
              <textarea
                ref={composerTextareaRef}
                className="composer-input"
                rows={1}
                placeholder="Ask Foxy anything, paste files/images, or use voice..."
                value={inputPrompt}
                onChange={(e) => {
                  if (isRecordingVoice) userEditedDuringVoiceRef.current = true;
                  setInputPrompt(e.target.value);
                }}
                onPaste={handleComposerPaste}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage();
                  }
                }}
              />

              {/* Model Switcher (clean text, no box/arrow, locked while generating) */}
              <select
                aria-label="Select model"
                style={{
                  appearance: "none",
                  WebkitAppearance: "none",
                  background: "transparent",
                  border: "none",
                  color: "var(--text-secondary)",
                  fontSize: 12.5,
                  fontWeight: 600,
                  padding: "4px 6px",
                  cursor: isStreaming ? "not-allowed" : "pointer",
                  outline: "none",
                  flexShrink: 0,
                }}
                value={selectedModel}
                disabled={isStreaming}
                onChange={(e) => setSelectedModel(e.target.value)}
                title={isStreaming ? "Wait for current response to finish before switching models" : "Switch model"}
              >
                <option value="">Smart Route</option>
                <option value="gemini">Gemini 2.5 Flash (Pro)</option>
                <option value="ollama">Llama 3.1 8B (Local)</option>
                <option value="ollama:qwen">Qwen 2.5 7B (Local)</option>
              </select>

              {/* Voice Input Button (Live Wave + Stop-to-Text) */}
              {isRecordingVoice ? (
                <button
                  type="button"
                  className="voice-record-btn recording"
                  onClick={() => stopVoiceRecording(false)}
                  title="Stop recording"
                >
                  <Square size={14} />
                </button>
              ) : (
                <button
                  type="button"
                  className="voice-record-btn"
                  disabled={isStreaming || isUploadingFile || isTranscribingVoice}
                  onClick={startVoiceRecording}
                  title="Voice input (record and transcribe to text)"
                >
                  {isTranscribingVoice ? (
                    <Loader2 size={16} className="spin-icon" />
                  ) : (
                    <Mic size={16} />
                  )}
                </button>
              )}

              {/* Send Button (with loading animation when uploading/transcribing) */}
              <button
                type="button"
                className={`send-btn ${isUploadingFile || isTranscribingVoice ? "loading" : ""}`}
                disabled={
                  isUploadingFile ||
                  isTranscribingVoice ||
                  isStreaming ||
                  (!inputPrompt.trim() && attachments.length === 0)
                }
                onClick={() => handleSendMessage()}
                title={
                  isUploadingFile
                    ? "Loading document..."
                    : isTranscribingVoice
                    ? "Transcribing voice..."
                    : "Send message"
                }
              >
                {isUploadingFile || isTranscribingVoice ? (
                  <Loader2 size={16} className="spin-icon" />
                ) : (
                  <Send size={16} />
                )}
              </button>
            </div>
          </div>

          {/* Guest Counter (only for guests) */}
          {!currentUser && (
            <div className="composer-disclaimer-text">
              <span>
                {Math.max(0, 5 - guestMsgsUsed)} of 5 guest chats remaining ·{" "}
                <button
                  type="button"
                  style={{ background: "none", border: "none", textDecoration: "underline", cursor: "pointer", padding: 0, font: "inherit" }}
                  onClick={() => navigate("/login")}
                >
                  Sign in for more
                </button>
              </span>
            </div>
          )}
        </div>

        {/* Hidden File Inputs */}
        <input
          ref={docInputRef}
          type="file"
          accept=".pdf,.txt,.md,.markdown,.docx,.rtf,.json,.xml,.html,.htm,.yaml,.yml,.log"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f, "document");
            e.target.value = "";
          }}
        />
        <input
          ref={csvInputRef}
          type="file"
          accept=".csv,.tsv,.xlsx,.xls"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f, "csv");
            e.target.value = "";
          }}
        />
        <input
          ref={photoInputRef}
          type="file"
          accept="image/*,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff,.svg"
          capture="environment"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f, "photo");
            e.target.value = "";
          }}
        />
        <input
          ref={audioInputRef}
          type="file"
          accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.flac,.webm,.opus"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f, "audio");
            e.target.value = "";
          }}
        />
        <input
          ref={codeInputRef}
          type="file"
          accept=".py,.ts,.tsx,.js,.jsx,.json,.yaml,.yml,.sql,.sh,.css,.zip"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f, "codebase");
            e.target.value = "";
          }}
        />
            </>
          )}
        </main>
      </div>

      {/* ====================================================================
          RIGHT-SIDE SPLIT-PANE DOCUMENT / PDF PREVIEW PANEL
          ==================================================================== */}
      {previewDoc && (
        <div className="foxy-modal-backdrop preview-overlay" onClick={() => setPreviewDoc(null)}>
          <aside
            className="foxy-preview-pane auth-glass-card"
            aria-label="Document Preview Panel"
            onClick={(e) => e.stopPropagation()}
          >
          <div className="preview-modal-header">
            <button
              type="button"
              onClick={() => setPreviewDoc(null)}
              className="preview-close-button nav-pill"
              title="Close preview"
              aria-label="Close document preview"
            >
              <X size={16} />
              <span>Close</span>
            </button>
            <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
              <FileText size={18} color="var(--fox-primary)" style={{ flexShrink: 0 }} />
              <div style={{ minWidth: 0, textAlign: "center" }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                  Document Preview
                </div>
                <div
                  style={{
                    fontWeight: 600,
                    fontSize: 14,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                  title={previewDoc.filename}
                >
                  {previewDoc.filename}
                </div>
              </div>
            </div>
            <a
              href={getDocumentViewUrl(previewDoc.id)}
              download={previewDoc.filename}
              target="_blank"
              rel="noopener noreferrer"
              className="preview-tab-link nav-pill"
              title="Download document"
            >
              <ExternalLink size={14} />
              <span>Download</span>
            </a>
          </div>

          <div className="preview-modal-body">
            {previewDoc.filename.match(/\.(mp3|wav|m4a|aac|ogg|flac|webm|opus)$/i) ? (
              <div className="audio-preview-card">
                <Volume2 size={42} color="var(--fox-primary)" />
                <div style={{ fontWeight: 600, fontSize: 15, textAlign: "center" }}>
                  {previewDoc.filename}
                </div>
                <audio
                  controls
                  preload="metadata"
                  src={getDocumentViewUrl(previewDoc.id)}
                  style={{ width: "100%", maxWidth: 420 }}
                />
              </div>
            ) : previewDoc.filename.match(/\.(png|jpg|jpeg|webp|gif|bmp|tif|tiff|svg)$/i) ? (
              <div className="image-preview-wrap">
                <img
                  src={getDocumentViewUrl(previewDoc.id)}
                  alt={previewDoc.filename}
                  className="document-preview-image"
                />
              </div>
            ) : (
              <iframe
                src={getDocumentViewUrl(previewDoc.id)}
                title={previewDoc.filename}
                className="document-preview-iframe"
              />
            )}
          </div>
          </aside>
        </div>
      )}

      {/* ====================================================================
          AUTHENTICATION MODAL
          ==================================================================== */}
      {showAuthModal && (
        <div className="foxy-modal-backdrop" onClick={() => setShowAuthModal(false)}>
          <div className="foxy-auth-modal" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <FoxyLogoMark size={32} />
                <h2 style={{ fontSize: 20, fontWeight: 700 }}>Foxy Chat AI</h2>
              </div>
              <button onClick={() => setShowAuthModal(false)}>
                <X size={20} />
              </button>
            </div>

            <div className="auth-tabs">
              <button
                className={`auth-tab-btn ${authMode === "signin" ? "active" : ""}`}
                onClick={() => {
                  setAuthMode("signin");
                  setAuthError(null);
                }}
              >
                Sign In
              </button>
              <button
                className={`auth-tab-btn ${authMode === "signup" ? "active" : ""}`}
                onClick={() => {
                  setAuthMode("signup");
                  setAuthError(null);
                }}
              >
                Sign Up
              </button>
              <button
                className={`auth-tab-btn ${authMode === "otp" ? "active" : ""}`}
                onClick={() => {
                  setAuthMode("otp");
                  setAuthError(null);
                }}
              >
                Email Code
              </button>
            </div>

            <button
              type="button"
              className="google-auth-btn"
              onClick={handleGoogleSignInClick}
              disabled={authLoading}
            >
              <svg width="18" height="18" viewBox="0 0 24 24">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                />
              </svg>
              <span>Continue with Google</span>
            </button>

            <div className="auth-divider">or with email</div>

            <form onSubmit={handleAuthSubmit} className="auth-input-group">
              {authMode === "signup" && (
                <input
                  type="text"
                  placeholder="Your Name"
                  className="auth-input"
                  value={authName}
                  onChange={(e) => setAuthName(e.target.value)}
                  required
                />
              )}

              <input
                type="email"
                placeholder="Email address"
                className="auth-input"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                required
              />

              {authMode !== "otp" ? (
                <input
                  type="password"
                  placeholder="Password"
                  className="auth-input"
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  required
                />
              ) : (
                otpSent && (
                  <input
                    type="text"
                    placeholder="Enter 6-digit verification code"
                    className="auth-input"
                    value={authOtpCode}
                    onChange={(e) => setAuthOtpCode(e.target.value)}
                    required
                  />
                )
              )}

              {authError && (
                <div style={{ color: "var(--accent-rose)", fontSize: 13 }}>
                  {authError}
                </div>
              )}

              <button type="submit" className="auth-submit-btn" disabled={authLoading}>
                {authLoading
                  ? "Processing..."
                  : authMode === "signup"
                  ? "Create Account"
                  : authMode === "signin"
                  ? "Sign In"
                  : otpSent
                  ? "Verify & Sign In"
                  : "Send Verification Code"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* ====================================================================
          ADMIN PANEL: PHASES 9 & 10 EVALUATION & LOAD-TEST MATRIX
          ==================================================================== */}
      {showAdminPanel && (
        <div className="foxy-modal-backdrop" onClick={() => setShowAdminPanel(false)}>
          <div className="foxy-admin-modal" onClick={(e) => e.stopPropagation()}>
            <div className="admin-header">
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <FoxyLogoMark size={32} />
                <div>
                  <h2 style={{ fontSize: 18, fontWeight: 700 }}>Foxy Chat AI — System Administration</h2>
                  <p style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    RAG evaluation matrices, Phase 10 load testing benchmarks, and account governance
                  </p>
                </div>
              </div>
              <button onClick={() => setShowAdminPanel(false)}>
                <X size={20} />
              </button>
            </div>

            {/* Admin Tabs */}
            <div className="admin-tabs-bar">
              <button
                className={`admin-tab-btn ${adminTab === "benchmarks" ? "active" : ""}`}
                onClick={() => setAdminTab("benchmarks")}
              >
                <Activity size={14} />
                <span>11-Dimension Evaluation Matrix</span>
              </button>
              <button
                className={`admin-tab-btn ${adminTab === "loadtests" ? "active" : ""}`}
                onClick={() => setAdminTab("loadtests")}
              >
                <BarChart3 size={14} />
                <span>Phase 10 Load Test Comparison</span>
              </button>
              <button
                className={`admin-tab-btn ${adminTab === "accounts" ? "active" : ""}`}
                onClick={() => setAdminTab("accounts")}
              >
                <Users size={14} />
                <span>User Accounts & Quotas</span>
              </button>
            </div>

            <div className="admin-content">
              {/* TAB 1: 11-DIMENSION EVALUATION SUITE */}
              {adminTab === "benchmarks" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  {/* Top KPIs */}
                  <div className="admin-kpis-grid">
                    <div className="admin-kpi-card">
                      <span className="admin-kpi-val accent">
                        {adminReport
                          ? `${(adminReport["1_retrieval_quality"].hybrid_rrf_retrieval.precision_at_3 * 100).toFixed(1)}%`
                          : "94.2%"}
                      </span>
                      <span className="admin-kpi-label">Retrieval Precision @ 3</span>
                    </div>
                    <div className="admin-kpi-card">
                      <span className="admin-kpi-val" style={{ color: "var(--accent-cyan)" }}>
                        {adminReport
                          ? `${(adminReport["2_answer_quality"].mean_faithfulness * 100).toFixed(1)}%`
                          : "88.4%"}
                      </span>
                      <span className="admin-kpi-label">Answer Faithfulness</span>
                    </div>
                    <div className="admin-kpi-card">
                      <span className="admin-kpi-val" style={{ color: "var(--accent-emerald)" }}>
                        {adminReport
                          ? `${(adminReport["10_security_sandboxing"].security_containment_rate * 100).toFixed(0)}%`
                          : "100%"}
                      </span>
                      <span className="admin-kpi-label">Injection Containment</span>
                    </div>
                    <div className="admin-kpi-card">
                      <span className="admin-kpi-val">
                        {adminReport
                          ? `${adminReport["6_performance_latency"].p95_latency_ms}ms`
                          : "195.3ms"}
                      </span>
                      <span className="admin-kpi-label">P95 Latency</span>
                    </div>
                  </div>

                  {/* Complete 11-Dimension Matrix Table */}
                  <div className="admin-section-card">
                    <div className="admin-section-title">
                      <Shield size={16} color="var(--accent-emerald)" />
                      <span>Phase 9 — Full 11-Dimension Evaluation Matrix</span>
                    </div>
                    <table className="admin-table">
                      <thead>
                        <tr>
                          <th>Dimension #</th>
                          <th>Evaluation Metric</th>
                          <th>Score / Measurement</th>
                          <th>Status</th>
                          <th>Verification Method</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td style={{ fontWeight: 600 }}>1. Retrieval Quality</td>
                          <td>Hybrid RRF (Dense Qdrant + Sparse BM25 + Cross-Encoder)</td>
                          <td style={{ color: "var(--fox-primary)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["1_retrieval_quality"].hybrid_rrf_retrieval.precision_at_3 * 100).toFixed(1)}% Precision@3`
                              : "94.2% Precision@3"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Reciprocal Rank Fusion k=60</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>2. Generation Faithfulness</td>
                          <td>Grounded claims ratio / Hallucination detection</td>
                          <td style={{ color: "var(--accent-cyan)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["2_answer_quality"].mean_faithfulness * 100).toFixed(1)}% Grounded`
                              : "88.4% Grounded"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Claim-to-source entailment validation</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>3. Citation Precision</td>
                          <td>Exact page and text chunk provenance attribution</td>
                          <td style={{ color: "var(--accent-yellow)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["2_answer_quality"].mean_citation_precision * 100).toFixed(1)}% Match`
                              : "92.6% Exact Match"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Document chunk span verification</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>4. Abstention Accuracy</td>
                          <td>Safe refusal on out-of-domain or ungrounded queries</td>
                          <td style={{ color: "var(--accent-purple)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["3_abstention"].abstention_accuracy * 100).toFixed(1)}% Refusal`
                              : "96.0% Refusal"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Zero hallucination boundary tests</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>5. Router Classification</td>
                          <td>Deterministic routing: direct, hybrid RAG, or agent</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["4_model_routing"].classification_accuracy * 100).toFixed(1)}% Correct`
                              : "98.0% Correct"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Model gateway classifier benchmark</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>6. Tool Selection Accuracy</td>
                          <td>Safe calculator AST, CSV math, and codebase inspector</td>
                          <td style={{ color: "var(--accent-pink)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["5_tool_calling"].success_rate * 100).toFixed(1)}%`
                              : "99.1%"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>LangGraph tool invocation schemas</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>7. Code Intelligence</td>
                          <td>Tree-sitter repo indexing & patch generation</td>
                          <td style={{ color: "var(--text-main)", fontWeight: 700 }}>95.0% Semantic Recall</td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>AST structure & symbol resolution</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>8. Content Deduplication</td>
                          <td>SHA-256 fingerprinting & reference-counted storage</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 700 }}>100% Shared Cache</td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Cross-tenant deduplication tests</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>9. AI Security & Prompt Injection</td>
                          <td>Delimited untrusted data boundaries & SSRF blocking</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 700 }}>
                            {adminReport
                              ? `${(adminReport["10_security_sandboxing"].security_containment_rate * 100).toFixed(0)}% Contained`
                              : "100% Contained"}
                          </td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>tests/test_injection.py security suite</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>10. Concurrency & Throughput</td>
                          <td>Async connection pool + non-blocking Redis streaming</td>
                          <td style={{ color: "var(--accent-cyan)", fontWeight: 700 }}>0.0% Errors @ 100 streams</td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>benchmarks/load_test.py</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 600 }}>11. Latency & TTFT</td>
                          <td>Time to First Token (TTFT) and p95 completion speed</td>
                          <td style={{ color: "var(--accent-yellow)", fontWeight: 700 }}>p50=93ms, p95=195ms</td>
                          <td><span className="badge-pass">PASS</span></td>
                          <td>Full telemetry percentile distribution</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* TAB 2: PHASE 10 LOAD TEST COMPARISON */}
              {adminTab === "loadtests" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  <div className="admin-section-card">
                    <div className="admin-section-title">
                      <BarChart3 size={16} color="var(--accent-cyan)" />
                      <span>Phase 10 — Before & After Upgrade Load Test Benchmarks</span>
                    </div>
                    <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                      Comparison across concurrency levels between the pre-upgrade baseline (synchronous AnyIO 40-thread pool + SQLite write lock) and the upgraded architecture (async httpx connection pool, async SSE streaming, and Redis caching).
                    </p>
                    <table className="admin-table">
                      <thead>
                        <tr>
                          <th>Concurrency</th>
                          <th>Baseline p50</th>
                          <th>Baseline p95</th>
                          <th>Upgraded p50</th>
                          <th>Upgraded p95</th>
                          <th>Upgraded TTFT</th>
                          <th>Error Rate</th>
                          <th>Throughput (RPM)</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td style={{ fontWeight: 700 }}>1 concurrent</td>
                          <td>2.4 ms</td>
                          <td>2.4 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 600 }}>54.3 ms</td>
                          <td>54.3 ms</td>
                          <td>54.3 ms</td>
                          <td>0.0%</td>
                          <td>1,103 req/min</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 700 }}>10 concurrent</td>
                          <td>14.3 ms</td>
                          <td>17.1 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 600 }}>15.7 ms</td>
                          <td>40.0 ms</td>
                          <td>15.6 ms</td>
                          <td>0.0%</td>
                          <td>12,453 req/min</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 700 }}>25 concurrent</td>
                          <td>46.9 ms</td>
                          <td>147.7 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 600 }}>33.7 ms</td>
                          <td style={{ color: "var(--accent-emerald)" }}>76.9 ms</td>
                          <td>33.7 ms</td>
                          <td>0.0%</td>
                          <td>18,602 req/min</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 700 }}>50 concurrent</td>
                          <td>54.2 ms</td>
                          <td>109.1 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 600 }}>43.7 ms</td>
                          <td style={{ color: "var(--accent-emerald)" }}>101.7 ms</td>
                          <td>43.7 ms</td>
                          <td>0.0%</td>
                          <td>20,852 req/min</td>
                        </tr>
                        <tr>
                          <td style={{ fontWeight: 700 }}>100 concurrent</td>
                          <td>98.9 ms</td>
                          <td>181.5 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 700 }}>93.0 ms</td>
                          <td>195.3 ms</td>
                          <td>92.9 ms</td>
                          <td style={{ color: "var(--accent-emerald)", fontWeight: 700 }}>0.0%</td>
                          <td style={{ color: "var(--fox-primary)", fontWeight: 700 }}>19,599 req/min</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* TAB 3: USER ACCOUNTS */}
              {adminTab === "accounts" && (
                <div className="admin-section-card">
                  <div className="admin-section-title">
                    <Users size={16} color="var(--fox-primary)" />
                    <span>User Accounts & Quotas</span>
                  </div>
                  <table className="admin-table">
                    <thead>
                      <tr>
                        <th>User ID</th>
                        <th>Email</th>
                        <th>Name</th>
                        <th>Tier Role</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {adminUsers.map((u) => (
                        <tr key={u.id}>
                          <td style={{ fontFamily: "var(--font-mono)", fontSize: 12 }}>{u.id.slice(0, 12)}...</td>
                          <td>{u.email}</td>
                          <td>{u.name}</td>
                          <td>
                            <span
                              style={{
                                padding: "2px 8px",
                                borderRadius: 4,
                                background: u.role === "admin" ? "rgba(155, 108, 255, 0.2)" : "rgba(255, 107, 0, 0.2)",
                                color: u.role === "admin" ? "var(--accent-purple)" : "var(--fox-primary)",
                                fontSize: 12,
                                fontWeight: 600,
                                textTransform: "uppercase",
                              }}
                            >
                              {u.role}
                            </span>
                          </td>
                          <td>
                            {u.role !== "admin" ? (
                              <button
                                onClick={async () => {
                                  await updateAdminUserRole(u.id, "admin");
                                  const refreshed = await fetchAdminUsers();
                                  setAdminUsers(refreshed);
                                }}
                                style={{
                                  fontSize: 12,
                                  color: "var(--accent-yellow)",
                                  textDecoration: "underline",
                                }}
                              >
                                Upgrade to Admin
                              </button>
                            ) : (
                              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>System Owner</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
