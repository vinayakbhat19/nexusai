import React, { useState, useEffect, useRef } from "react";
import { ArrowLeft, ArrowRight, X, Sun, Moon } from "lucide-react";
import {
  BlobBackground,
  ScorePill,
  AbstainBadge,
  StatTile,
  FilterPill,
  DistBar,
} from "../components/VapourPrimitives";
import {
  fetchConfig,
  fetchAdminOverview,
  fetchAdminPerformance,
  fetchAdminEvaluation,
  fetchAdminLogs,
} from "../api";

export function FoxyLogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 128 128"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M64 52 V32 M74 70 L92 80 M54 70 L36 80"
        stroke="oklch(20% 0.02 230)"
        strokeWidth="10"
        strokeLinecap="round"
      />
      <circle cx="64" cy="64" r="16" fill="oklch(20% 0.02 230)" />
      <circle cx="64" cy="22" r="11" fill="oklch(45% 0.17 150)" className="ldot" />
      <circle cx="100" cy="86" r="11" fill="oklch(20% 0.02 230)" />
      <circle cx="28" cy="86" r="11" fill="oklch(20% 0.02 230)" />
    </svg>
  );
}

/* ============================================================================
   1. /intro — VapourIntro (7s animated logo splash -> /)
   ============================================================================ */
export function VapourIntro({ onDone }: { onDone: () => void }) {
  useEffect(() => {
    const t = window.setTimeout(onDone, 4200);
    return () => window.clearTimeout(t);
  }, [onDone]);

  return (
    <div className="vapour-intro-page">
      <BlobBackground />
      <div className="hero-unit">
        <div className="logomark">
          <FoxyLogoMark size={130} />
        </div>
        <div className="intro-name-mask">
          <div className="intro-name">Foxy AI</div>
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
   0. / — VapourWelcome (Marketing landing page for guests)
   ============================================================================ */
const DEMO_PROMPTS = [
  "Summarize my placement prep PDF",
  "Compare React Server Components vs Vite",
  "Explain RAG hybrid search",
  "Draft an internship follow-up email",
  "Find key deadlines in syllabus.pdf",
];

const DEMO_ANSWER =
  "Hybrid search combines dense vector similarity with BM25 keyword matching, then re-ranks the merged top candidates so exact terms and semantic meaning both score high.";

export function VapourWelcome({
  onNavigate,
}: {
  onNavigate: (path: string) => void;
}) {
  const [demoInput, setDemoInput] = useState("");
  const [userBubble, setUserBubble] = useState("");
  const [thinking, setThinking] = useState(false);
  const [typedAnswer, setTypedAnswer] = useState("");
  const [showSources, setShowSources] = useState(false);
  const [isAnimating, setIsAnimating] = useState(false);
  const runIdRef = useRef(0);

  const runDemo = (question: string) => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const id = ++runIdRef.current;
    if (reduced) {
      setDemoInput("");
      setUserBubble(question);
      setThinking(false);
      setTypedAnswer(DEMO_ANSWER);
      setShowSources(true);
      setIsAnimating(false);
      return;
    }

    setIsAnimating(true);
    setDemoInput("");
    setUserBubble("");
    setThinking(false);
    setTypedAnswer("");
    setShowSources(false);

    let i = 0;
    const typeQuestion = () => {
      if (runIdRef.current !== id) return;
      if (i <= question.length) {
        setDemoInput(question.slice(0, i));
        const ch = question[i - 1] || "";
        const delay = ch === "\n" ? 160 : /[.,!?]/.test(ch) ? 90 : 32;
        i++;
        window.setTimeout(typeQuestion, delay);
      } else {
        window.setTimeout(() => {
          if (runIdRef.current !== id) return;
          setDemoInput("");
          setUserBubble(question);
          setThinking(true);
          window.setTimeout(() => {
            if (runIdRef.current !== id) return;
            setThinking(false);
            let j = 0;
            const typeAns = () => {
              if (runIdRef.current !== id) return;
              if (j <= DEMO_ANSWER.length) {
                setTypedAnswer(DEMO_ANSWER.slice(0, j));
                j++;
                window.setTimeout(typeAns, 18);
              } else {
                setShowSources(true);
                setIsAnimating(false);
              }
            };
            typeAns();
          }, 1400);
        }, 200);
      }
    };
    typeQuestion();
  };

  useEffect(() => {
    const t = window.setTimeout(() => runDemo(DEMO_PROMPTS[2]), 1800);
    return () => {
      runIdRef.current++;
      window.clearTimeout(t);
    };
  }, []);

  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="vapour-welcome-page">
      <BlobBackground />
      <header className="foxy-floating-nav">
        <button type="button" className="nav-pill" onClick={() => onNavigate("/")}>
          <FoxyLogoMark size={22} />
          <span>Foxy AI</span>
        </button>

        <nav className="nav-seg">
          <button type="button" className="nav-seg-btn" onClick={() => scrollTo("features")}>
            Features
          </button>
          <button type="button" className="nav-seg-btn" onClick={() => scrollTo("pricing")}>
            Pricing
          </button>
          <button type="button" className="nav-seg-btn" onClick={() => scrollTo("about")}>
            About
          </button>
        </nav>

        <div style={{ display: "flex", gap: 8 }}>
          <button type="button" className="nav-pill" onClick={() => onNavigate("/login")}>
            Log in
          </button>
          <button
            type="button"
            className="vapour-btn-dark"
            style={{ height: 40, padding: "0 18px", fontSize: 13.5 }}
            onClick={() => onNavigate("/chat")}
          >
            Get started
          </button>
        </div>
      </header>

      <main className="vapour-welcome-main">
        <div className="vapour-beta-badge">Now in open beta</div>
        <h1 className="vapour-landing-headline">
          Ask anything.
          <br />
          Get answers.
        </h1>
        <p className="vapour-landing-sub">
          Foxy AI searches your uploaded notes, live web sources, and study files—showing
          exactly where every answer came from.
        </p>

        <div className="vapour-cta-row">
          <button
            type="button"
            className="vapour-btn-dark"
            onClick={() => onNavigate("/chat")}
          >
            <span>Get started free</span>
            <ArrowRight size={18} />
          </button>
          <button
            type="button"
            className="vapour-btn-glass"
            onClick={() => scrollTo("preview-demo")}
          >
            See how it works
          </button>
          <button
            type="button"
            className="vapour-btn-glass"
            onClick={() => onNavigate("/chat")}
          >
            Try as guest
          </button>
        </div>

        <div className="suggestion-pills">
          {DEMO_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              className="suggestion-pill"
              onClick={() => {
                scrollTo("preview-demo");
                runDemo(p);
              }}
            >
              {p}
            </button>
          ))}
        </div>

        <section id="preview-demo" className="vapour-demo-card">
          <div className="composer-input-row">
            <input
              aria-label="Demo question input"
              className="composer-input"
              readOnly
              value={demoInput}
              placeholder="Ask anything, or paste a link, or drop a file"
            />
            <button
              type="button"
              className="composer-ask-btn"
              disabled={isAnimating}
              onClick={() => runDemo(DEMO_PROMPTS[2])}
            >
              Ask Foxy AI
            </button>
          </div>

          {userBubble && (
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <div
                style={{
                  padding: "10px 16px",
                  borderRadius: 999,
                  background: "var(--text-primary)",
                  color: "var(--text-on-dark)",
                  fontSize: 14,
                }}
              >
                {userBubble}
              </div>
            </div>
          )}

          {thinking && (
            <div className="thinking-dots" aria-label="Thinking">
              <span />
              <span />
              <span />
            </div>
          )}

          {typedAnswer && (
            <div role="status" aria-live="polite" style={{ fontSize: 17, lineHeight: 1.62 }}>
              {typedAnswer}
              {!showSources && <span className="typing-cursor" />}
            </div>
          )}

          {showSources && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              <span className="nav-pill" style={{ height: 32, fontSize: 12 }}>
                rag-notes.pdf
              </span>
              <span className="nav-pill" style={{ height: 32, fontSize: 12 }}>
                qdrant.tech/hybrid
              </span>
              <span className="nav-pill" style={{ height: 32, fontSize: 12 }}>
                lecture-04.md
              </span>
            </div>
          )}
        </section>

        <section id="features" className="vapour-section-grid">
          <div className="auth-glass-card" style={{ padding: 24 }}>
            <h3 style={{ margin: "0 0 8px" }}>Grounded in your files</h3>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: 14.5 }}>
              Upload PDFs, slides, and CSVs. Every claim links back to the source page.
            </p>
          </div>
          <div id="pricing" className="auth-glass-card" style={{ padding: 24 }}>
            <h3 style={{ margin: "0 0 8px" }}>Free during open beta</h3>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: 14.5 }}>
              Generous daily query quotas for students and placement prep teams.
            </p>
          </div>
          <div id="about" className="auth-glass-card" style={{ padding: 24 }}>
            <h3 style={{ margin: "0 0 8px" }}>Honest abstention</h3>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: 14.5 }}>
              When neither your files nor the web have the answer, Foxy AI says so clearly.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}

/* ============================================================================
   2. /signup — VapourSignUp
   ============================================================================ */
export function VapourSignUp({
  onNavigate,
  onSignUp,
  loading,
  error,
}: {
  onNavigate: (path: string) => void;
  onSignUp: (name: string, email: string, password: string) => Promise<void>;
  loading: boolean;
  error: string | null;
}) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  return (
    <div className="foxy-landing-container">
      <BlobBackground />
      <div className="foxy-auth-modal auth-glass-card">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <button type="button" className="nav-pill" onClick={() => onNavigate("/")}>
            <FoxyLogoMark size={20} />
            <span>Foxy AI</span>
          </button>
          <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--text-secondary)" }}>
            CREATE ACCOUNT
          </span>
        </div>

        <h1 style={{ fontFamily: "var(--font-display)", fontSize: 28, margin: 0 }}>
          Sign up
        </h1>

        <form
          className="auth-input-group"
          onSubmit={(e) => {
            e.preventDefault();
            onSignUp(name, email, password);
          }}
        >
          <label className="sr-only" htmlFor="signup-name">Name</label>
          <input
            id="signup-name"
            type="text"
            className="auth-input"
            placeholder="Your name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <label className="sr-only" htmlFor="signup-email">Email</label>
          <input
            id="signup-email"
            type="email"
            className="auth-input"
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <label className="sr-only" htmlFor="signup-password">Password</label>
          <input
            id="signup-password"
            type="password"
            className="auth-input"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          {error && <div style={{ color: "var(--score-low)", fontSize: 13 }}>{error}</div>}
          <button type="submit" className="auth-submit-btn" disabled={loading}>
            {loading ? "Creating account..." : "Create account"}
          </button>
        </form>

        <div style={{ textAlign: "center", fontSize: 13.5, color: "var(--text-secondary)" }}>
          Already have an account?{" "}
          <button
            type="button"
            style={{ background: "none", border: "none", fontWeight: 700, cursor: "pointer", textDecoration: "underline" }}
            onClick={() => onNavigate("/login")}
          >
            Log in
          </button>
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
   3. /login — VapourSignIn
   ============================================================================ */
export function VapourSignIn({
  onNavigate,
  onSignIn,
  loading,
  error,
}: {
  onNavigate: (path: string) => void;
  onSignIn: (email: string, password: string) => Promise<void>;
  loading: boolean;
  error: string | null;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  return (
    <div className="foxy-landing-container">
      <BlobBackground />
      <div className="foxy-auth-modal auth-glass-card">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <button type="button" className="nav-pill" onClick={() => onNavigate("/")}>
            <FoxyLogoMark size={20} />
            <span>Foxy AI</span>
          </button>
          <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--text-secondary)" }}>
            WELCOME BACK
          </span>
        </div>

        <h1 style={{ fontFamily: "var(--font-display)", fontSize: 28, margin: 0 }}>
          Log in
        </h1>

        <form
          className="auth-input-group"
          onSubmit={(e) => {
            e.preventDefault();
            onSignIn(email, password);
          }}
        >
          <label className="sr-only" htmlFor="login-email">Email</label>
          <input
            id="login-email"
            type="email"
            className="auth-input"
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <label className="sr-only" htmlFor="login-password">Password</label>
          <input
            id="login-password"
            type="password"
            className="auth-input"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          {error && <div style={{ color: "var(--score-low)", fontSize: 13 }}>{error}</div>}
          <button type="submit" className="auth-submit-btn" disabled={loading}>
            {loading ? "Signing in..." : "Log in"}
          </button>
        </form>

        <div style={{ textAlign: "center", fontSize: 13.5, color: "var(--text-secondary)" }}>
          New to Foxy AI?{" "}
          <button
            type="button"
            style={{ background: "none", border: "none", fontWeight: 700, cursor: "pointer", textDecoration: "underline" }}
            onClick={() => onNavigate("/signup")}
          >
            Sign up
          </button>
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
   4. /verify — VapourOtp (6-digit inputs, single-paste, 60s countdown)
   ============================================================================ */
export function VapourOtp({
  email,
  onNavigate,
  onVerify,
  onResend,
  error,
}: {
  email: string;
  onNavigate: (path: string) => void;
  onVerify: (code: string) => Promise<void>;
  onResend: () => Promise<void>;
  error: string | null;
}) {
  const [digits, setDigits] = useState<string[]>(["", "", "", "", "", ""]);
  const [secondsLeft, setSecondsLeft] = useState(60);
  const [shake, setShake] = useState(false);
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const t = window.setTimeout(() => setSecondsLeft((s) => s - 1), 1000);
    return () => window.clearTimeout(t);
  }, [secondsLeft]);

  useEffect(() => {
    if (error) {
      setShake(true);
      const t = window.setTimeout(() => setShake(false), 400);
      return () => window.clearTimeout(t);
    }
  }, [error]);

  const handlePaste = (e: React.ClipboardEvent) => {
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    e.preventDefault();
    const next = Array.from({ length: 6 }, (_, i) => pasted[i] || "");
    setDigits(next);
    refs.current[Math.min(5, pasted.length - 1)]?.focus();
  };

  return (
    <div className="foxy-landing-container">
      <BlobBackground />
      <div className="foxy-auth-modal auth-glass-card">
        <button
          type="button"
          className="nav-pill"
          style={{ alignSelf: "flex-start" }}
          onClick={() => onNavigate("/signup")}
          aria-label="Back to sign up"
        >
          <ArrowLeft size={16} />
          <span>Back</span>
        </button>

        <h1 style={{ fontFamily: "var(--font-display)", fontSize: 26, margin: 0 }}>
          Verify code
        </h1>
        <p style={{ margin: 0, fontSize: 14, color: "var(--text-secondary)" }}>
          Enter the 6-digit code sent to {email || "your email"}.
        </p>

        <div className={`otp-grid ${shake ? "shake" : ""}`} onPaste={handlePaste}>
          {digits.map((d, i) => (
            <input
              key={i}
              ref={(el) => { refs.current[i] = el; }}
              aria-label={`Verification digit ${i + 1}`}
              className="otp-digit"
              inputMode="numeric"
              maxLength={1}
              value={d}
              onChange={(e) => {
                const val = e.target.value.replace(/\D/g, "").slice(-1);
                const next = [...digits];
                next[i] = val;
                setDigits(next);
                if (val && i < 5) refs.current[i + 1]?.focus();
              }}
              onKeyDown={(e) => {
                if (e.key === "Backspace" && !digits[i] && i > 0) {
                  refs.current[i - 1]?.focus();
                }
              }}
            />
          ))}
        </div>

        {error && <div style={{ color: "var(--score-low)", fontSize: 13 }}>{error}</div>}

        <button
          type="button"
          className="auth-submit-btn"
          onClick={() => onVerify(digits.join(""))}
        >
          Verify
        </button>

        <div style={{ textAlign: "center", fontSize: 13, color: "var(--text-secondary)" }}>
          {secondsLeft > 0 ? (
            <span>Resend code in {secondsLeft}s</span>
          ) : (
            <button
              type="button"
              style={{ background: "none", border: "none", fontWeight: 700, cursor: "pointer", textDecoration: "underline" }}
              onClick={() => {
                setSecondsLeft(60);
                onResend();
              }}
            >
              Code expired — resend?
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
   10. /settings — VapourSettings (Role-gated: Admin Capabilities, User Account/Usage/Billing)
   ============================================================================ */
export function VapourSettings({
  onBack,
  themeMode,
  onToggleTheme,
  isLoggedIn = false,
  isAdmin = false,
  onNavigate,
  user,
}: {
  onBack: () => void;
  themeMode: string;
  onToggleTheme: () => void;
  isLoggedIn?: boolean;
  isAdmin?: boolean;
  onNavigate?: (path: string) => void;
  user?: { name?: string; email?: string; role?: string } | null;
}) {
  const [activeCat, setActiveCat] = useState(isLoggedIn ? "Account" : "Appearance");
  const [bgMotion, setBgMotion] = useState(true);
  const [textSize, setTextSize] = useState<"Small" | "Default" | "Large">(() => {
    const saved = localStorage.getItem("foxy_text_size");
    return saved === "small" ? "Small" : saved === "large" ? "Large" : "Default";
  });
  const [webSearch, setWebSearch] = useState(true);
  const [readFiles, setReadFiles] = useState(true);
  const [runCode, setRunCode] = useState(true);
  const [voiceInput, setVoiceInput] = useState(true);
  const [notifyFinish, setNotifyFinish] = useState(true);
  const [notifyEmail, setNotifyEmail] = useState(false);
  const [soundOn, setSoundOn] = useState(true);
  const [keepHistory, setKeepHistory] = useState(true);
  const [helpImprove, setHelpImprove] = useState(false);
  const [fullName, setFullName] = useState(user?.name || "User");
  const [email, setEmail] = useState(user?.email || "");
  const [driveConnected, setDriveConnected] = useState(false);
  const [showProModal, setShowProModal] = useState(false);
  const [usage, setUsage] = useState<{ used: number; limit: number }>({ used: 0, limit: 50 });

  useEffect(() => {
    if (!isLoggedIn) return;
    const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
    fetch("/api/usage", { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.used === "number") setUsage({ used: d.used, limit: d.limit || 50 });
      })
      .catch(() => {});
  }, [isLoggedIn]);

  const handleTextSizeChange = (sz: "Small" | "Default" | "Large") => {
    setTextSize(sz);
    const val = sz.toLowerCase();
    localStorage.setItem("foxy_text_size", val);
    document.documentElement.setAttribute("data-text-size", val);
  };

  const categories = [
    ...(isLoggedIn ? ["Account"] : []),
    "Appearance",
    ...(isAdmin ? ["Capabilities"] : []),
    "Plugins",
    "Notifications",
    "Privacy and data",
    ...(isLoggedIn ? ["Usage", "Billing"] : []),
  ];

  const [acctModal, setAcctModal] = useState<"email" | "password" | null>(null);
  const [acctNewEmail, setAcctNewEmail] = useState("");
  const [acctNewPassword, setAcctNewPassword] = useState("");
  const [acctOtp, setAcctOtp] = useState("");
  const [acctOtpSent, setAcctOtpSent] = useState(false);
  const [acctMsg, setAcctMsg] = useState("");
  const [acctErr, setAcctErr] = useState("");
  const [, setAvatarUrl] = useState<string>("");

  const scrollCat = (cat: string) => {
    setActiveCat(cat);
    document.getElementById(`settings-${cat.toLowerCase().replace(/\s+/g, "-")}`)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="settings-panel">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button type="button" className="nav-pill" onClick={onBack} aria-label="Back to chat">
            <ArrowLeft size={16} />
            <span>Back</span>
          </button>
          <h1 className="history-title" style={{ margin: 0 }}>SETTINGS</h1>
        </div>
      </div>

      <div className="settings-layout">
        <aside className="settings-sidebar" aria-label="Settings categories">
          {categories.map((c) => (
            <button
              key={c}
              type="button"
              className={`settings-nav-item ${activeCat === c ? "active" : ""}`}
              onClick={() => scrollCat(c)}
            >
              {c}
            </button>
          ))}
        </aside>

        <div className="settings-grid">
          {!isLoggedIn && (
            <div className="settings-section-card" style={{ borderColor: "var(--accent-border)" }}>
              <div className="settings-row">
                <div>
                  <strong>Guest mode</strong>
                  <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                    You have up to 5 free chats. Sign in to unlock Account, Plugins, Usage &amp; Billing.
                  </div>
                </div>
                <button
                  type="button"
                  className="vapour-btn-dark"
                  style={{ height: 38, padding: "0 18px", fontSize: 13 }}
                  onClick={() => onNavigate?.("/login")}
                >
                  Sign in
                </button>
              </div>
            </div>
          )}

          {isLoggedIn && (
            <section id="settings-account" className="settings-section-card">
            <h2 className="settings-section-title">Account</h2>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <div
                style={{
                  width: 48,
                  height: 48,
                  borderRadius: 999,
                  background: "var(--text-primary)",
                  color: "var(--text-on-dark)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontWeight: 700,
                }}
              >
                {fullName.charAt(0).toUpperCase()}
              </div>
              <label className="nav-pill" style={{ cursor: "pointer" }}>
            Change photo
            <input
              type="file"
              accept="image/*"
              style={{ display: "none" }}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = async () => {
                  const dataUrl = String(reader.result || "");
                  setAvatarUrl(dataUrl);
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  if (token) {
                    await fetch("/api/account/avatar", {
                      method: "POST",
                      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                      body: JSON.stringify({ avatar_url: dataUrl }),
                    });
                  }
                };
                reader.readAsDataURL(file);
              }}
            />
          </label>
            </div>
            <div>
              <label className="settings-field-label" htmlFor="set-fullname">Full name</label>
              <input id="set-fullname" className="auth-input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="settings-field-label" htmlFor="set-email">Email</label>
              <input id="set-email" className="auth-input" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="settings-row">
              <div>
                <strong>Password</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Last changed 2 October</div>
              </div>
              <button type="button" className="nav-pill" disabled style={{ opacity: 0.6, cursor: "not-allowed" }} title="Coming soon">Change · Coming soon</button>
            </div>
            <div className="settings-row" style={{ borderColor: "var(--score-low)" }}>
              <div>
                <strong style={{ color: "var(--score-low)" }}>Delete account</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Removes every chat and file. This cannot be undone.
                </div>
              </div>
              <button
                type="button"
                className="nav-pill"
                style={{ color: "var(--score-low)" }}
                onClick={() => window.confirm("Delete account permanently?")}
              >
                Delete
              </button>
            </div>
          </section>
          )}

          <section id="settings-appearance" className="settings-section-card">
            <h2 className="settings-section-title">Appearance</h2>
            <div className="settings-row">
              <div>
                <strong>Theme</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Current: {themeMode}</div>
              </div>
              <div className="settings-seg">
                <button type="button" className={`nav-seg-btn ${themeMode === "light" ? "active" : ""}`} onClick={() => themeMode !== "light" && onToggleTheme()}>Light</button>
                <button type="button" className={`nav-seg-btn ${themeMode === "dark" ? "active" : ""}`} onClick={() => themeMode !== "dark" && onToggleTheme()}>Dark</button>
              </div>
            </div>
            <div className="settings-row">
              <div>
                <strong>Background motion</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>The drifting colour behind the app. Off saves battery.</div>
              </div>
              <input aria-label="Background motion" type="checkbox" checked={bgMotion} onChange={(e) => setBgMotion(e.target.checked)} />
            </div>
            <div className="settings-row">
              <div>
                <strong>Text size</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Applies to answers and your messages</div>
              </div>
              <div className="settings-seg">
                {(["Small", "Default", "Large"] as const).map((sz) => (
                  <button key={sz} type="button" className={`nav-seg-btn ${textSize === sz ? "active" : ""}`} onClick={() => handleTextSizeChange(sz)}>
                    {sz}
                  </button>
                ))}
              </div>
            </div>
          </section>

          {isAdmin && (
            <section id="settings-capabilities" className="settings-section-card">
              <h2 className="settings-section-title">Capabilities</h2>
              <div className="settings-row">
                <div><strong>Web search</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Look things up when they need to be current</div></div>
                <input aria-label="Web search" type="checkbox" checked={webSearch} onChange={(e) => setWebSearch(e.target.checked)} />
              </div>
              <div className="settings-row">
                <div><strong>Read my files</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Use documents you&apos;ve shared as a source</div></div>
                <input aria-label="Read my files" type="checkbox" checked={readFiles} onChange={(e) => setReadFiles(e.target.checked)} />
              </div>
              <div className="settings-row">
                <div><strong>Run code</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Execute snippets to check an answer</div></div>
                <input aria-label="Run code" type="checkbox" checked={runCode} onChange={(e) => setRunCode(e.target.checked)} />
              </div>
              <div className="settings-row">
                <div><strong>Voice input</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Dictate instead of typing</div></div>
                <input aria-label="Voice input" type="checkbox" checked={voiceInput} onChange={(e) => setVoiceInput(e.target.checked)} />
              </div>
            </section>
          )}

          <section id="settings-plugins" className="settings-section-card">
            <h2 className="settings-section-title">Plugins</h2>
            <div className="settings-row">
              <div><strong>Calendar</strong><div style={{ fontSize: 13, color: isLoggedIn ? "var(--accent-text)" : "var(--text-secondary)" }}>{isLoggedIn ? "Connected" : "Sign in to connect"}</div></div>
              {isLoggedIn ? (
                <span className="score-pill high">Connected</span>
              ) : (
                <button type="button" className="nav-pill" onClick={() => onNavigate?.("/login")}>Sign in</button>
              )}
            </div>
            <div className="settings-row">
              <div><strong>GitHub</strong><div style={{ fontSize: 13, color: isLoggedIn ? "var(--accent-text)" : "var(--text-secondary)" }}>{isLoggedIn ? "Connected" : "Sign in to connect"}</div></div>
              {isLoggedIn ? (
                <span className="score-pill high">Connected</span>
              ) : (
                <button type="button" className="nav-pill" onClick={() => onNavigate?.("/login")}>Sign in</button>
              )}
            </div>
            <div className="settings-row">
              <div><strong>Drive</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>{!isLoggedIn ? "Sign in to connect" : driveConnected ? "Connected" : "Not connected"}</div></div>
              {isLoggedIn ? (
                <button type="button" className="nav-pill" onClick={() => setDriveConnected((v) => !v)}>
                  {driveConnected ? "Disconnect" : "Connect"}
                </button>
              ) : (
                <button type="button" className="nav-pill" onClick={() => onNavigate?.("/login")}>Sign in</button>
              )}
            </div>
          </section>

          <section id="settings-notifications" className="settings-section-card">
            <h2 className="settings-section-title">Notifications</h2>
            <div className="settings-row">
              <div><strong>When a long answer finishes</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Useful if you switch tabs while waiting</div></div>
              <input aria-label="Notify on finish" type="checkbox" checked={notifyFinish} onChange={(e) => setNotifyFinish(e.target.checked)} />
            </div>
            <div className="settings-row">
              <div><strong>Product news by email</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Roughly once a month</div></div>
              <input aria-label="Product news by email" type="checkbox" checked={notifyEmail} onChange={(e) => setNotifyEmail(e.target.checked)} />
            </div>
            <div className="settings-row">
              <div><strong>Sound</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>A soft tone when an answer lands</div></div>
              <input aria-label="Sound" type="checkbox" checked={soundOn} onChange={(e) => setSoundOn(e.target.checked)} />
            </div>
          </section>

          <section id="settings-privacy-and-data" className="settings-section-card">
            <h2 className="settings-section-title">Privacy and data</h2>
            <div className="settings-row">
              <div><strong>Keep my chat history</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Turning this off deletes chats as you close them</div></div>
              <input aria-label="Keep my chat history" type="checkbox" checked={keepHistory} onChange={(e) => setKeepHistory(e.target.checked)} />
            </div>
            <div className="settings-row">
              <div><strong>Help improve Foxy</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Share anonymised feedback to improve retrieval</div></div>
              <input aria-label="Help improve Foxy" type="checkbox" checked={helpImprove} onChange={(e) => setHelpImprove(e.target.checked)} />
            </div>
          </section>

          {isLoggedIn && (
            <>
              <section id="settings-usage" className="settings-section-card">
                <h2 className="settings-section-title">Usage</h2>
                <div className="settings-row" style={{ flexDirection: "column", alignItems: "stretch" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                    <span>Monthly messages</span>
                    <span>{usage.used} / {usage.limit}</span>
                  </div>
                  <div className="dist-bar-track" style={{ marginTop: 8 }}>
                    <div className="dist-bar-fill" style={{ width: `${Math.min(100, (usage.used / Math.max(1, usage.limit)) * 100)}%` }} />
                  </div>
                </div>
              </section>

              <section id="settings-billing" className="settings-section-card">
                <h2 className="settings-section-title">Billing</h2>
                <div className="settings-row">
                  <div><strong>Free plan</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>500 messages a month · 2 GB of files</div></div>
                  <button
                    type="button"
                    className="vapour-btn-dark"
                    style={{ height: 38, padding: "0 18px", fontSize: 13 }}
                    onClick={() => setShowProModal(true)}
                  >
                    Upgrade to Pro · ₹99
                  </button>
                </div>
              </section>
            </>
          )}
        </div>
      </div>
      {acctModal && (
        <div style={{ position: "fixed", inset: 0, background: "rgba(15,23,42,0.45)", backdropFilter: "blur(6px)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
          <div className="settings-section-card" style={{ width: 420, maxWidth: "92vw", padding: 24 }}>
            <h3 style={{ margin: "0 0 8px", fontSize: 18 }}>
              {acctModal === "email" ? "Change Email (OTP Verified)" : "Change Password (OTP Verified)"}
            </h3>
            {acctErr && <div style={{ color: "#dc2626", fontSize: 13, marginBottom: 8 }}>{acctErr}</div>}
            {acctMsg && <div style={{ color: "#059669", fontSize: 13, marginBottom: 8 }}>{acctMsg}</div>}
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {acctModal === "email" ? (
                <input className="auth-input" type="email" placeholder="New email address" value={acctNewEmail} onChange={(e) => setAcctNewEmail(e.target.value)} />
              ) : (
                <input className="auth-input" type="password" placeholder="New password (min 8 chars)" value={acctNewPassword} onChange={(e) => setAcctNewPassword(e.target.value)} />
              )}
              <div style={{ display: "flex", gap: 8 }}>
                <input className="auth-input" placeholder="6-digit OTP" value={acctOtp} onChange={(e) => setAcctOtp(e.target.value)} />
                <button
                  type="button"
                  className="nav-pill"
                  style={{ flexShrink: 0 }}
                  onClick={async () => {
                    setAcctErr("");
                    setAcctMsg("");
                    const targetEmail = acctModal === "email" ? acctNewEmail.trim() : (user?.email || "");
                    if (!targetEmail) { setAcctErr("Enter email first"); return; }
                    const res = await fetch("/api/auth/send-otp", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ email: targetEmail }),
                    });
                    if (res.ok) { setAcctOtpSent(true); setAcctMsg(`OTP sent to ${targetEmail}`); }
                    else { setAcctErr("Failed to send OTP"); }
                  }}
                >
                  {acctOtpSent ? "Resend OTP" : "Send OTP"}
                </button>
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 16 }}>
              <button type="button" className="nav-pill" onClick={() => setAcctModal(null)}>Cancel</button>
              <button
                type="button"
                className="vapour-btn-dark"
                onClick={async () => {
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  if (!token) return;
                  setAcctErr("");
                  const endpoint = acctModal === "email" ? "/api/account/email" : "/api/account/password";
                  const body = acctModal === "email"
                    ? { new_email: acctNewEmail, otp: acctOtp }
                    : { new_password: acctNewPassword, otp: acctOtp };
                  const res = await fetch(endpoint, {
                    method: "POST",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify(body),
                  });
                  const d = await res.json();
                  if (!res.ok) { setAcctErr(d.detail || "Update failed"); return; }
                  setAcctModal(null);
                  window.location.reload();
                }}
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}

      {showProModal && (
        <div className="foxy-modal-backdrop" onClick={() => setShowProModal(false)}>
          <div className="foxy-auth-modal auth-glass-card" onClick={(e) => e.stopPropagation()}>
            <span className="vapour-beta-badge" style={{ alignSelf: "flex-start", marginBottom: 0 }}>
              PRO PLAN · ₹99 / MONTH
            </span>
            <h2 style={{ fontFamily: "var(--font-display)", fontSize: 24, margin: 0 }}>
              Upgrade to Foxy Pro
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: "var(--text-secondary)", lineHeight: 1.5 }}>
              Unlock unlimited daily chats beyond 50 messages, priority Gemini 2.5 Flash access, and 10 GB of document storage for just <strong>₹99/month</strong>.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="nav-pill" onClick={() => setShowProModal(false)}>
                Maybe later
              </button>
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 40, padding: "0 20px", fontSize: 13.5 }}
                onClick={async () => {
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  await fetch("/api/account/upgrade", {
                    method: "POST",
                    headers: token ? { Authorization: `Bearer ${token}` } : {},
                  }).catch(() => {});
                  setShowProModal(false);
                  window.location.reload();
                }}
              >
                Upgrade for ₹99
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/* ============================================================================
   11. /account — AccountPages (Full profile management matching 1ecc76e2)
   ============================================================================ */
export function AccountPages({
  user,
  onSignOut,
  onBack,
  onNavigate,
}: {
  user: { name?: string; email?: string; role?: string } | null;
  onSignOut: () => void;
  onBack: () => void;
  onNavigate?: (path: string) => void;
}) {
  const [fullName, setFullName] = useState(user?.name || "Vinayak Bhat");
  const [callMe, setCallMe] = useState(
    localStorage.getItem("foxy_call_me") || (user?.name || "Vinayak").split(" ")[0]
  );
  const [nicknameSaved, setNicknameSaved] = useState(false);
  const [confirmSignOut, setConfirmSignOut] = useState(false);
  const [showProModal, setShowProModal] = useState(false);
  const [twoStep, setTwoStep] = useState(false);
  const [githubConnected, setGithubConnected] = useState(false);
  const [usage, setUsage] = useState<{ used: number; limit: number }>({ used: 0, limit: 50 });

  const [sessions, setSessions] = useState<Array<{ id: string; device: string; location: string; current?: boolean }>>([]);
  const [plugins, setPlugins] = useState<{
    github: boolean;
    github_username?: string;
    gdrive: boolean;
    gdrive_email?: string;
    mcp: boolean;
    mcp_servers: Array<{ id: string; name: string; url: string; has_api_key?: boolean }>;
  }>({
    github: false,
    gdrive: false,
    mcp: false,
    mcp_servers: [],
  });
  const [pluginModal, setPluginModal] = useState<"github" | "gdrive" | "mcp" | null>(null);
  const [acctModal, setAcctModal] = useState<"email" | "password" | null>(null);
  const [acctNewEmail, setAcctNewEmail] = useState("");
  const [acctNewPassword, setAcctNewPassword] = useState("");
  const [acctOtp, setAcctOtp] = useState("");
  const [acctOtpSent, setAcctOtpSent] = useState(false);
  const [acctMsg, setAcctMsg] = useState("");
  const [acctErr, setAcctErr] = useState("");
  const [avatarUrl, setAvatarUrl] = useState<string>("");
  const [ghTokenInput, setGhTokenInput] = useState("");
  const [gdTokenInput, setGdTokenInput] = useState("");
  const [mcpNameInput, setMcpNameInput] = useState("");
  const [mcpUrlInput, setMcpUrlInput] = useState("");
  const [mcpKeyInput, setMcpKeyInput] = useState("");
  const [pluginErr, setPluginErr] = useState("");
  const [pluginBusy, setPluginBusy] = useState(false);

  const refreshPlugins = () => {
    const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
    if (!token) return;
    fetch("/api/plugins/status", { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) {
          setPlugins({
            github: Boolean(d.github),
            github_username: d.github_username || undefined,
            gdrive: Boolean(d.gdrive),
            gdrive_email: d.gdrive_email || undefined,
            mcp: Boolean(d.mcp),
            mcp_servers: Array.isArray(d.mcp_servers) ? d.mcp_servers : [],
          });
        }
      })
      .catch(() => {});
  };

  useEffect(() => {
    const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
    if (!token) return;
    const headers = { Authorization: `Bearer ${token}` };
    fetch("/api/usage", { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.used === "number") setUsage({ used: d.used, limit: d.limit || 50 });
      })
      .catch(() => {});
    fetch("/api/account/sessions", { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && Array.isArray(d.sessions)) setSessions(d.sessions);
      })
      .catch(() => {});
    refreshPlugins();
  }, []);

  return (
    <div className="settings-panel">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <button type="button" className="nav-pill" onClick={onBack}>
          <ArrowLeft size={16} />
          <span>Back</span>
        </button>
        <button
          type="button"
          className="nav-pill"
          style={{ background: "var(--score-low)", color: "#fff", borderColor: "transparent" }}
          onClick={() => setConfirmSignOut(true)}
        >
          Sign out
        </button>
      </div>
      <h1 className="history-title" style={{ margin: 0 }}>YOUR ACCOUNT</h1>
      <p className="welcome-subtitle" style={{ margin: 0 }}>
        Who you are, how you get in, what&apos;s signed in right now, and how to leave.
      </p>

      <section className="settings-section-card">
        <h2 className="settings-section-title">Profile</h2>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                width: 48,
                height: 48,
                borderRadius: 999,
                background: "var(--text-primary)",
                color: "var(--text-on-dark)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 700,
              }}
            >
              {fullName.charAt(0).toUpperCase()}
            </div>
            <div>
              <strong>{fullName}</strong>
              <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                Joined 27 November 2026 · {user?.role === "admin" ? "Admin" : "Free plan"}
              </div>
            </div>
          </div>
          <button type="button" className="nav-pill">Change photo</button>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div>
            <label className="settings-field-label" htmlFor="acct-fullname">Full name</label>
            <input id="acct-fullname" className="auth-input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div>
            <label className="settings-field-label" htmlFor="acct-callme">What Foxy calls you</label>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                id="acct-callme"
                className="auth-input"
                value={callMe}
                onChange={(e) => {
                  setCallMe(e.target.value);
                  setNicknameSaved(false);
                }}
              />
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 44, padding: "0 18px", fontSize: 13, flexShrink: 0 }}
                onClick={async () => {
                  const clean = callMe.trim();
                  localStorage.setItem("foxy_call_me", clean);
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  await fetch("/api/memory/profile", {
                    method: "POST",
                    headers: {
                      "Content-Type": "application/json",
                      ...(token ? { Authorization: `Bearer ${token}` } : {}),
                    },
                    body: JSON.stringify({ preferred_name: clean }),
                  }).catch(() => {});
                  setNicknameSaved(true);
                }}
              >
                {nicknameSaved ? "Saved" : "Save"}
              </button>
            </div>
          </div>
        </div>

        <div className="settings-row">
          <div>
            <strong>Email</strong>
            <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
              {user?.email || "guest@foxy.ai"} · verified
            </div>
          </div>
          <button type="button" className="nav-pill" onClick={() => { setAcctErr(""); setAcctMsg(""); setAcctOtpSent(false); setAcctOtp(""); setAcctModal("email"); }}>Change</button>
        </div>
      </section>

      <section className="settings-section-card">
        <h2 className="settings-section-title">Security</h2>
        <div className="settings-row">
          <div><strong>Password</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Last changed 2 October</div></div>
          <button type="button" className="nav-pill" onClick={() => { setAcctErr(""); setAcctMsg(""); setAcctOtpSent(false); setAcctOtp(""); setAcctModal("password"); }}>Change</button>
        </div>
        <div className="settings-row">
          <div><strong>Two-step verification</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>A code from your authenticator app on every new sign-in</div></div>
          <input aria-label="Two-step verification" type="checkbox" checked={twoStep} onChange={(e) => setTwoStep(e.target.checked)} />
        </div>
        <div className="settings-row">
          <div><strong>Recovery codes</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Ten one-time codes, for when you lose your phone</div></div>
          <button type="button" className="nav-pill" disabled style={{ opacity: 0.6, cursor: "not-allowed" }} title="Coming soon">Generate · Coming soon</button>
        </div>
      </section>

      <section className="settings-section-card">
        <h2 className="settings-section-title">Connected accounts</h2>
        <div className="settings-row">
          <div><strong>Google</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>{user?.email || "Not connected"} · you sign in with this</div></div>
          <button type="button" className="nav-pill" disabled style={{ opacity: 0.6, cursor: "not-allowed" }} title="Coming soon">Disconnect · Coming soon</button>
        </div>
        <div className="settings-row">
          <div>
            <strong>GitHub</strong>
            <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
              {plugins.github ? `Connected as @${plugins.github_username || "user"}` : "Not connected"}
            </div>
          </div>
          {plugins.github ? (
            <button
              type="button"
              className="nav-pill"
              onClick={async () => {
                const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                if (!token) return;
                await fetch("/api/plugins/github", { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
                refreshPlugins();
              }}
            >
              Disconnect
            </button>
          ) : (
            <button type="button" className="nav-pill" onClick={() => { setPluginErr(""); setPluginModal("github"); }}>
              Connect
            </button>
          )}
        </div>
        <div className="settings-row">
          <div>
            <strong>Google Drive</strong>
            <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
              {plugins.gdrive ? `Connected (${plugins.gdrive_email || "Drive"})` : "Not connected"}
            </div>
          </div>
          {plugins.gdrive ? (
            <button
              type="button"
              className="nav-pill"
              onClick={async () => {
                const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                if (!token) return;
                await fetch("/api/plugins/gdrive", { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
                refreshPlugins();
              }}
            >
              Disconnect
            </button>
          ) : (
            <button type="button" className="nav-pill" onClick={() => { setPluginErr(""); setPluginModal("gdrive"); }}>
              Connect
            </button>
          )}
        </div>
        <div className="settings-row">
          <div>
            <strong>External MCP Servers</strong>
            <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
              {plugins.mcp_servers.length > 0
                ? `${plugins.mcp_servers.length} custom/provider MCP server(s) connected`
                : "No external MCP servers connected"}
            </div>
          </div>
          <button type="button" className="nav-pill" onClick={() => { setPluginErr(""); setPluginModal("mcp"); }}>
            Add MCP
          </button>
        </div>
        {plugins.mcp_servers.map((srv) => (
          <div key={srv.id} className="settings-row" style={{ paddingLeft: 16, background: "rgba(0,0,0,0.02)", borderRadius: 10 }}>
            <div>
              <strong>{srv.name}</strong>
              <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{srv.url}</div>
            </div>
            <button
              type="button"
              className="nav-pill"
              onClick={async () => {
                const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                if (!token) return;
                await fetch(`/api/plugins/mcp/${srv.id}`, { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
                refreshPlugins();
              }}
            >
              Remove
            </button>
          </div>
        ))}
      </section>

      {pluginModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15, 23, 42, 0.45)",
            backdropFilter: "blur(6px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
          }}
        >
          <div className="settings-section-card" style={{ width: 420, maxWidth: "92vw", padding: 24 }}>
            <h3 style={{ margin: "0 0 8px", fontSize: 18 }}>
              {pluginModal === "github" && "Connect GitHub"}
              {pluginModal === "gdrive" && "Connect Google Drive"}
              {pluginModal === "mcp" && "Add External MCP Server"}
            </h3>
            {pluginErr && <div style={{ color: "#dc2626", fontSize: 13, marginBottom: 10 }}>{pluginErr}</div>}

            {pluginModal === "github" && (
              <>
                <button
                  type="button"
                  className="vapour-btn-dark"
                  style={{ width: "100%", marginBottom: 12 }}
                  onClick={() => {
                    const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token") || "";
                    window.location.href = `/api/plugins/github/oauth/start?token=${encodeURIComponent(token)}`;
                  }}
                >
                  Continue with GitHub OAuth
                </button>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginBottom: 12 }}>
                  Or paste a GitHub Personal Access Token (verified live against api.github.com).
                </p>
                <input
                  className="auth-input"
                  type="password"
                  placeholder="ghp_..."
                  value={ghTokenInput}
                  onChange={(e) => setGhTokenInput(e.target.value)}
                />
              </>
            )}

            {pluginModal === "gdrive" && (
              <>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginBottom: 12 }}>
                  Paste your Google Drive OAuth access token.
                </p>
                <input
                  className="auth-input"
                  type="password"
                  placeholder="ya29...."
                  value={gdTokenInput}
                  onChange={(e) => setGdTokenInput(e.target.value)}
                />
              </>
            )}

            {pluginModal === "mcp" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <input
                  className="auth-input"
                  placeholder="Server name (e.g. Linear MCP)"
                  value={mcpNameInput}
                  onChange={(e) => setMcpNameInput(e.target.value)}
                />
                <input
                  className="auth-input"
                  placeholder="https://mcp.example.com/sse"
                  value={mcpUrlInput}
                  onChange={(e) => setMcpUrlInput(e.target.value)}
                />
                <input
                  className="auth-input"
                  type="password"
                  placeholder="API Key / Bearer Token (optional)"
                  value={mcpKeyInput}
                  onChange={(e) => setMcpKeyInput(e.target.value)}
                />
              </div>
            )}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 16 }}>
              <button type="button" className="nav-pill" onClick={() => setPluginModal(null)}>Cancel</button>
              <button
                type="button"
                className="vapour-btn-dark"
                disabled={pluginBusy}
                onClick={async () => {
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  if (!token) return;
                  setPluginBusy(true);
                  setPluginErr("");
                  try {
                    let res: Response;
                    if (pluginModal === "github") {
                      res = await fetch("/api/plugins/github", {
                        method: "POST",
                        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                        body: JSON.stringify({ token: ghTokenInput }),
                      });
                    } else if (pluginModal === "gdrive") {
                      res = await fetch("/api/plugins/gdrive", {
                        method: "POST",
                        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                        body: JSON.stringify({ access_token: gdTokenInput, email: user?.email }),
                      });
                    } else {
                      res = await fetch("/api/plugins/mcp", {
                        method: "POST",
                        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                        body: JSON.stringify({ name: mcpNameInput, url: mcpUrlInput, api_key: mcpKeyInput }),
                      });
                    }
                    const data = await res.json();
                    if (!res.ok) {
                      setPluginErr(data.detail || "Connection failed");
                    } else {
                      setGhTokenInput("");
                      setGdTokenInput("");
                      setMcpNameInput("");
                      setMcpUrlInput("");
                      setMcpKeyInput("");
                      setPluginModal(null);
                      refreshPlugins();
                    }
                  } catch {
                    setPluginErr("Network error");
                  } finally {
                    setPluginBusy(false);
                  }
                }}
              >
                {pluginBusy ? "Connecting..." : "Save"}
              </button>
            </div>
          </div>
        </div>
      )}

      <section className="settings-section-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2 className="settings-section-title">Where you&apos;re signed in</h2>
          <button type="button" className="nav-pill" onClick={onSignOut}>Sign out everywhere</button>
        </div>
        {sessions.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Loading active sessions...</div>
        ) : (
          sessions.map((s) => (
            <div key={s.id} className="settings-row">
              <div>
                <strong>{s.device}</strong>
                <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  {s.current ? "This device" : s.location}
                </div>
              </div>
              {s.current ? (
                <span className="score-pill high">NOW</span>
              ) : (
                <button type="button" className="nav-pill" onClick={() => setSessions((prev) => prev.filter((x) => x.id !== s.id))}>
                  End
                </button>
              )}
            </div>
          ))
        )}
      </section>

      {user?.role === "admin" && (
        <section className="settings-section-card" style={{ borderColor: "var(--accent-border)" }}>
          <h2 className="settings-section-title">Admin &amp; Evaluation Console</h2>
          <div className="settings-row">
            <div>
              <strong>Model Config &amp; Evaluation</strong>
              <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                Restricted to admin accounts.
              </div>
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="nav-pill"
                onClick={() => onNavigate?.("/asta/admin/new")}
              >
                Model Config
              </button>
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 38, padding: "0 18px", fontSize: 13 }}
                onClick={() => onNavigate?.("/asta/admin/new/eval")}
              >
                Evaluation
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="settings-section-card">
        <h2 className="settings-section-title">Plan &amp; daily usage</h2>
        <div className="settings-row" style={{ flexDirection: "column", alignItems: "stretch" }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
            <span>Daily usage</span>
            <span>{usage.used} / {usage.limit} queries</span>
          </div>
          <div className="dist-bar-track" style={{ marginTop: 8 }}>
            <div className="dist-bar-fill" style={{ width: `${Math.min(100, (usage.used / Math.max(1, usage.limit)) * 100)}%` }} />
          </div>
        </div>
        <div className="settings-row">
          <div><strong>Free · ₹0 / month</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>500 messages a month · 2 GB of files</div></div>
          <button
            type="button"
            className="vapour-btn-dark"
            style={{ height: 38, padding: "0 18px", fontSize: 13 }}
            onClick={() => setShowProModal(true)}
          >
            Upgrade to Pro · ₹99
          </button>
        </div>
      </section>

      <section className="settings-section-card">
        <h2 className="settings-section-title">Leaving</h2>
        <div className="settings-row">
          <div><strong>Download everything</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Your chats and files, as one zip</div></div>
          <button
            type="button"
            className="nav-pill"
            onClick={async () => {
              const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
              if (!token) return;
              const res = await fetch("/api/account/export", { headers: { Authorization: `Bearer ${token}` } });
              if (!res.ok) return;
              const blob = new Blob([await res.text()], { type: "application/json" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = "foxy-export.json";
              a.click();
              URL.revokeObjectURL(url);
            }}
          >
            Export
          </button>
        </div>
        <div className="settings-row">
          <div><strong>Delete all conversations</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Keeps your account, clears the history</div></div>
          <button
            type="button"
            className="nav-pill"
            onClick={async () => {
              if (!window.confirm("Delete all conversations permanently?")) return;
              const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
              if (!token) return;
              await fetch("/api/account/conversations", { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
              window.location.reload();
            }}
          >
            Clear
          </button>
        </div>
        <div className="settings-row" style={{ borderColor: "var(--score-low)" }}>
          <div><strong style={{ color: "var(--score-low)" }}>Delete my account</strong><div style={{ fontSize: 13, color: "var(--text-secondary)" }}>Everything goes, permanently.</div></div>
          <button type="button" className="nav-pill" style={{ color: "var(--score-low)" }} onClick={() => window.confirm("Delete account permanently?")}>Delete</button>
        </div>
      </section>

      {acctModal && (
        <div style={{ position: "fixed", inset: 0, background: "rgba(15,23,42,0.45)", backdropFilter: "blur(6px)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
          <div className="settings-section-card" style={{ width: 420, maxWidth: "92vw", padding: 24 }}>
            <h3 style={{ margin: "0 0 8px", fontSize: 18 }}>
              {acctModal === "email" ? "Change Email (OTP Verified)" : "Change Password (OTP Verified)"}
            </h3>
            {acctErr && <div style={{ color: "#dc2626", fontSize: 13, marginBottom: 8 }}>{acctErr}</div>}
            {acctMsg && <div style={{ color: "#059669", fontSize: 13, marginBottom: 8 }}>{acctMsg}</div>}
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {acctModal === "email" ? (
                <input className="auth-input" type="email" placeholder="New email address" value={acctNewEmail} onChange={(e) => setAcctNewEmail(e.target.value)} />
              ) : (
                <input className="auth-input" type="password" placeholder="New password (min 8 chars)" value={acctNewPassword} onChange={(e) => setAcctNewPassword(e.target.value)} />
              )}
              <div style={{ display: "flex", gap: 8 }}>
                <input className="auth-input" placeholder="6-digit OTP" value={acctOtp} onChange={(e) => setAcctOtp(e.target.value)} />
                <button
                  type="button"
                  className="nav-pill"
                  style={{ flexShrink: 0 }}
                  onClick={async () => {
                    setAcctErr("");
                    setAcctMsg("");
                    const targetEmail = acctModal === "email" ? acctNewEmail.trim() : (user?.email || "");
                    if (!targetEmail) { setAcctErr("Enter email first"); return; }
                    const res = await fetch("/api/auth/send-otp", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ email: targetEmail }),
                    });
                    if (res.ok) { setAcctOtpSent(true); setAcctMsg(`OTP sent to ${targetEmail}`); }
                    else { setAcctErr("Failed to send OTP"); }
                  }}
                >
                  {acctOtpSent ? "Resend OTP" : "Send OTP"}
                </button>
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 16 }}>
              <button type="button" className="nav-pill" onClick={() => setAcctModal(null)}>Cancel</button>
              <button
                type="button"
                className="vapour-btn-dark"
                onClick={async () => {
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  if (!token) return;
                  setAcctErr("");
                  const endpoint = acctModal === "email" ? "/api/account/email" : "/api/account/password";
                  const body = acctModal === "email"
                    ? { new_email: acctNewEmail, otp: acctOtp }
                    : { new_password: acctNewPassword, otp: acctOtp };
                  const res = await fetch(endpoint, {
                    method: "POST",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify(body),
                  });
                  const d = await res.json();
                  if (!res.ok) { setAcctErr(d.detail || "Update failed"); return; }
                  setAcctModal(null);
                  window.location.reload();
                }}
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}

      {showProModal && (
        <div className="foxy-modal-backdrop" onClick={() => setShowProModal(false)}>
          <div className="foxy-auth-modal auth-glass-card" onClick={(e) => e.stopPropagation()}>
            <span className="vapour-beta-badge" style={{ alignSelf: "flex-start", marginBottom: 0 }}>
              PRO PLAN · ₹99 / MONTH
            </span>
            <h2 style={{ fontFamily: "var(--font-display)", fontSize: 24, margin: 0 }}>
              Upgrade to Foxy Pro
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: "var(--text-secondary)", lineHeight: 1.5 }}>
              Unlock unlimited daily chats beyond 50 messages, priority Gemini 2.5 Flash access, and 10 GB of document storage for just <strong>₹99/month</strong>.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="nav-pill" onClick={() => setShowProModal(false)}>
                Maybe later
              </button>
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 40, padding: "0 20px", fontSize: 13.5 }}
                onClick={async () => {
                  const token = localStorage.getItem("foxy_auth_token") || sessionStorage.getItem("foxy_auth_token");
                  await fetch("/api/account/upgrade", {
                    method: "POST",
                    headers: token ? { Authorization: `Bearer ${token}` } : {},
                  }).catch(() => {});
                  setShowProModal(false);
                  window.location.reload();
                }}
              >
                Upgrade for ₹99
              </button>
            </div>
          </div>
        </div>
      )}

      {confirmSignOut && (
        <div className="foxy-modal-backdrop" onClick={() => setConfirmSignOut(false)}>
          <div className="foxy-auth-modal auth-glass-card" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ fontFamily: "var(--font-display)", fontSize: 22, margin: 0 }}>
              Do you want to sign out?
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: "var(--text-secondary)" }}>
              You will need to sign in again to access your saved chats, documents, and account settings.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="nav-pill" onClick={() => setConfirmSignOut(false)}>
                Cancel
              </button>
              <button
                type="button"
                className="vapour-btn-dark"
                style={{ height: 40, padding: "0 20px", fontSize: 13.5, background: "var(--score-low)", color: "#fff" }}
                onClick={() => {
                  setConfirmSignOut(false);
                  onSignOut();
                }}
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/* ============================================================================
   12. VapourDark — Full-screen dark overlay menu
   ============================================================================ */
export function VapourDark({
  open,
  onClose,
  onNavigate,
  onToggleTheme,
  themeMode,
  onSignOut,
  isAdmin,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (path: string) => void;
  onToggleTheme: () => void;
  themeMode: string;
  onSignOut: () => void;
  isAdmin?: boolean;
}) {
  if (!open) return null;
  const links = [
    { label: "Chat", path: "/chat" },
    { label: "History", path: "/history" },
    { label: "Documents", path: "/documents" },
    { label: "Settings", path: "/settings" },
    { label: "Account", path: "/account" },
    ...(isAdmin ? [{ label: "Admin Console", path: "/asta/admin/new" }] : []),
  ];

  return (
    <div className="vapour-dark-overlay">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontFamily: "var(--font-display)", fontSize: 22 }}>FOXY AI</span>
        <button
          type="button"
          className="nav-pill"
          style={{ background: "oklch(22% 0.015 240)", color: "var(--text-on-dark)" }}
          onClick={onClose}
          aria-label="Close menu"
        >
          <X size={18} />
        </button>
      </div>

      <nav style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        {links.map((l) => (
          <button
            key={l.path}
            type="button"
            style={{
              background: "none",
              border: "none",
              color: "var(--text-on-dark)",
              fontFamily: "var(--font-display)",
              fontSize: 32,
              textAlign: "left",
              cursor: "pointer",
            }}
            onClick={() => {
              onClose();
              onNavigate(l.path);
            }}
          >
            {l.label}
          </button>
        ))}
      </nav>

      <div style={{ display: "flex", gap: 12 }}>
        <button
          type="button"
          className="nav-pill"
          style={{ background: "oklch(22% 0.015 240)", color: "var(--text-on-dark)" }}
          onClick={onToggleTheme}
        >
          {themeMode === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          <span>Toggle theme</span>
        </button>
        <button
          type="button"
          className="nav-pill"
          style={{ background: "oklch(22% 0.015 240)", color: "var(--text-on-dark)" }}
          onClick={() => {
            onClose();
            onSignOut();
          }}
        >
          Sign out
        </button>
      </div>
    </div>
  );
}

/* ============================================================================
   13. /asta/admin/new — VapourAdmin (Dark ground model config, live /config)
   ============================================================================ */
export function VapourAdmin({ onNavigate }: { onNavigate: (path: string) => void }) {
  const [model, setModel] = useState("loading...");
  const [temp, setTemp] = useState(0.2);
  const [ctx, setCtx] = useState(8192);
  const [overview, setOverview] = useState<any>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    fetchConfig()
      .then((cfg: any) => {
        if (cfg?.primary_model || cfg?.default_model) {
          setModel(cfg.primary_model || cfg.default_model);
        }
        if (typeof cfg?.temperature === "number") setTemp(cfg.temperature);
        if (typeof cfg?.context_window === "number") setCtx(cfg.context_window);
      })
      .catch(() => {});
    fetchAdminOverview()
      .then((ov) => setOverview(ov))
      .catch(() => {});
  }, []);

  return (
    <div className="admin-dark-ground">
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 32 }}>
        <button type="button" className="filter-pill" onClick={() => onNavigate("/chat")}>
          Foxy AI
        </button>
        <div style={{ display: "flex", gap: 8 }}>
          <FilterPill active={true} onClick={() => onNavigate("/asta/admin/new")}>Model config</FilterPill>
          <FilterPill active={false} onClick={() => onNavigate("/asta/admin/new/eval")}>Evaluation</FilterPill>
        </div>
      </header>

      <h1 style={{ fontFamily: "var(--font-display)", fontSize: 34, margin: "0 0 16px" }}>
        MODEL CONFIG
      </h1>
      {overview && (
        <div style={{ display: "flex", gap: 16, marginBottom: 24, fontSize: 13, color: "var(--text-tertiary)" }}>
          <span>Users: {overview.total_users ?? 0}</span>
          <span>Documents: {overview.total_documents ?? 0}</span>
          <span>Total Queries: {overview.total_queries ?? 0}</span>
        </div>
      )}

      <div className="admin-card" style={{ maxWidth: 680, display: "flex", flexDirection: "column", gap: 20 }}>
        <div>
          <label htmlFor="admin-model" style={{ display: "block", marginBottom: 8, fontSize: 13 }}>
            Primary Model
          </label>
          <select
            id="admin-model"
            className="auth-input"
            value={model}
            onChange={(e) => setModel(e.target.value)}
          >
            <option value={model}>{model}</option>
            <option value="qwen2.5:7b">qwen2.5:7b</option>
            <option value="llama3.1:8b">llama3.1:8b</option>
            <option value="gemini-2.5-flash">gemini-2.5-flash</option>
          </select>
        </div>

        <div>
          <label htmlFor="admin-temp" style={{ display: "block", marginBottom: 8, fontSize: 13 }}>
            Temperature: {temp}
          </label>
          <input
            id="admin-temp"
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={temp}
            onChange={(e) => setTemp(parseFloat(e.target.value))}
            style={{ width: "100%" }}
          />
        </div>

        <div>
          <label htmlFor="admin-ctx" style={{ display: "block", marginBottom: 8, fontSize: 13 }}>
            Context Window
          </label>
          <input
            id="admin-ctx"
            type="number"
            className="auth-input"
            value={ctx}
            onChange={(e) => setCtx(parseInt(e.target.value, 10) || 4096)}
          />
        </div>

        <button
          type="button"
          className="vapour-btn-dark"
          style={{ background: "var(--accent)", color: "#fff", alignSelf: "flex-start" }}
          onClick={() => setSaved(true)}
        >
          Save configuration
        </button>
        {saved && <span style={{ fontSize: 13, color: "var(--accent)" }}>Configuration saved.</span>}
      </div>
    </div>
  );
}

/* ============================================================================
   14. /asta/admin/new/eval — VapourEval (Live DB telemetry & logs)
   ============================================================================ */
export function VapourEval({ onNavigate }: { onNavigate: (path: string) => void }) {
  const [filter, setFilter] = useState("all");
  const [overview, setOverview] = useState<any>(null);
  const [perf, setPerf] = useState<any>(null);
  const [evalData, setEvalData] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([
      fetchAdminOverview().then(setOverview),
      fetchAdminPerformance().then(setPerf),
      fetchAdminEvaluation().then(setEvalData),
      fetchAdminLogs().then((rows) => setLogs(Array.isArray(rows) ? rows : [])),
    ]).finally(() => setLoading(false));
  }, []);

  const filteredRows = logs.filter((r) =>
    filter === "abstained" ? Boolean(r.abstained) : true
  );

  const avgScore =
    evalData?.average_faithfulness ??
    evalData?.avg_retrieval_score ??
    overview?.avg_retrieval_score ??
    0;
  const totalQueries = overview?.total_queries ?? logs.length ?? 0;
  const abstainRate =
    logs.length > 0
      ? `${((logs.filter((r) => r.abstained).length / logs.length) * 100).toFixed(1)}%`
      : "0.0%";
  const p95Latency = perf?.p95_latency_ms
    ? `${(perf.p95_latency_ms / 1000).toFixed(2)}s`
    : perf?.avg_latency_ms
    ? `${(perf.avg_latency_ms / 1000).toFixed(2)}s`
    : "0.00s";

  const highPct = logs.length
    ? Math.round((logs.filter((r) => (r.retrieval_score ?? r.score ?? 0) >= 0.7).length / logs.length) * 100)
    : 0;
  const midPct = logs.length
    ? Math.round(
        (logs.filter((r) => {
          const s = r.retrieval_score ?? r.score ?? 0;
          return s >= 0.4 && s < 0.7;
        }).length /
          logs.length) *
          100
      )
    : 0;
  const lowPct = logs.length ? Math.max(0, 100 - highPct - midPct) : 0;

  return (
    <div className="admin-dark-ground">
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 32 }}>
        <button type="button" className="filter-pill" onClick={() => onNavigate("/chat")}>
          Foxy AI
        </button>
        <div style={{ display: "flex", gap: 8 }}>
          <FilterPill active={false} onClick={() => onNavigate("/asta/admin/new")}>Model config</FilterPill>
          <FilterPill active={true} onClick={() => onNavigate("/asta/admin/new/eval")}>Evaluation</FilterPill>
        </div>
      </header>

      <h1 style={{ fontFamily: "var(--font-display)", fontSize: 34, margin: "0 0 24px" }}>
        EVALUATION
      </h1>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 16, marginBottom: 24 }}>
        <StatTile label="Avg retrieval score" value={Number(avgScore).toFixed(2)} />
        <StatTile label="Total queries" value={totalQueries} />
        <StatTile label="Abstention rate" value={abstainRate} />
        <StatTile label="p95 latency" value={p95Latency} />
      </div>

      <div className="admin-card" style={{ marginBottom: 24, display: "flex", flexDirection: "column", gap: 12 }}>
        <strong style={{ fontSize: 15 }}>Score distribution</strong>
        <DistBar range="0.70 - 1.00" pct={highPct} />
        <DistBar range="0.40 - 0.69" pct={midPct} />
        <DistBar range="0.00 - 0.39" pct={lowPct} />
      </div>

      <div className="admin-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
          <strong>Query log</strong>
          <div style={{ display: "flex", gap: 8 }}>
            <FilterPill active={filter === "all"} onClick={() => setFilter("all")}>All</FilterPill>
            <FilterPill active={filter === "abstained"} onClick={() => setFilter("abstained")}>Abstained</FilterPill>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {loading ? (
            <div style={{ color: "var(--text-tertiary)", fontSize: 13 }}>Loading live telemetry...</div>
          ) : filteredRows.length === 0 ? (
            <div style={{ color: "var(--text-tertiary)", fontSize: 13 }}>
              No query logs recorded yet. Send a chat message to populate live telemetry.
            </div>
          ) : (
            filteredRows.map((r, idx) => (
              <div
                key={r.id || idx}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "12px 0",
                  borderBottom: "1px solid oklch(100% 0 0 / 0.08)",
                }}
              >
                <span>{r.query || r.prompt || "Query"}</span>
                <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
                  <ScorePill score={Number(r.retrieval_score ?? r.score ?? 0)} />
                  <AbstainBadge abstained={Boolean(r.abstained)} />
                  <span style={{ fontFamily: "var(--font-mono)", fontSize: 12 }}>
                    {r.model || r.provider || "default"}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
