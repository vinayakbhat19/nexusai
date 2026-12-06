import React from "react";
import { X, FileText, ArrowRight } from "lucide-react";

export function BlobBackground() {
  return (
    <div className="foxy-backdrop" aria-hidden="true">
      <div className="blob b1" />
      <div className="blob b2" />
      <div className="blob b3" />
      <div className="grain" />
    </div>
  );
}

export function GlassPill({
  children,
  className = "",
  onClick,
}: {
  children: React.ReactNode;
  className?: string;
  onClick?: () => void;
}) {
  return (
    <div className={`nav-pill pill ${className}`} onClick={onClick}>
      {children}
    </div>
  );
}

export function GlassCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return <div className={`auth-glass-card ${className}`}>{children}</div>;
}

export function NavBar({
  activeTab,
  onSelectTab,
  rightSlot,
}: {
  activeTab: string;
  onSelectTab: (tab: string) => void;
  rightSlot?: React.ReactNode;
}) {
  return (
    <header className="foxy-floating-nav">
      <button type="button" className="nav-pill" onClick={() => onSelectTab("chat")}>
        <span>Foxy AI</span>
      </button>
      <nav className="nav-seg">
        {["chat", "history", "files", "settings"].map((tab) => (
          <button
            key={tab}
            type="button"
            className={`nav-seg-btn ${activeTab === tab ? "active" : ""}`}
            onClick={() => onSelectTab(tab)}
          >
            {tab.charAt(0).toUpperCase() + tab.slice(1)}
          </button>
        ))}
      </nav>
      <div>{rightSlot}</div>
    </header>
  );
}

export function InputBar({
  value,
  onChange,
  onSubmit,
  placeholder = "Ask anything, or paste a link, or drop a file",
}: {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
  placeholder?: string;
}) {
  return (
    <div className="composer-input-row">
      <textarea
        className="composer-input"
        rows={1}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            onSubmit();
          }
        }}
      />
      <button type="button" className="composer-ask-btn" onClick={onSubmit}>
        Ask
      </button>
    </div>
  );
}

export function MessageBubble({
  role,
  children,
}: {
  role: "user" | "assistant";
  children: React.ReactNode;
}) {
  return <div className={`msg-row ${role}`}>{children}</div>;
}

export interface VapourSourceCard {
  type: "web" | "file";
  favicon?: string;
  domain: string;
  title: string;
}

export function SourceFan({
  cards,
  onFileClick,
}: {
  cards: VapourSourceCard[];
  onFileClick?: (card: VapourSourceCard) => void;
}) {
  if (!cards.length) return null;
  return (
    <div className="source-fan">
      {cards.slice(0, 3).map((card, idx) => (
        <button
          key={`${card.domain}-${idx}`}
          type="button"
          className={`source-fan-card c${idx + 1}`}
          onClick={() => card.type === "file" && onFileClick?.(card)}
        >
          <span className="source-fan-domain">{card.domain}</span>
          <span className="source-fan-title">{card.title}</span>
          <ArrowRight size={14} />
        </button>
      ))}
    </div>
  );
}

export function PreviewPane({
  open,
  file,
  onClose,
}: {
  open: boolean;
  file: { name: string; type?: string; sizeKb?: number; addedAt?: string; usedInChats?: string[] } | null;
  onClose: () => void;
}) {
  if (!open || !file) return null;
  return (
    <aside className="preview-pane">
      <div className="preview-pane-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FileText size={18} />
          <strong>{file.name}</strong>
        </div>
        <button type="button" className="nav-pill" onClick={onClose} aria-label="Close preview">
          <X size={16} />
        </button>
      </div>
      <div className="preview-pane-meta">
        {file.sizeKb ? `${file.sizeKb} KB` : ""} {file.addedAt ? `· ${file.addedAt}` : ""}
      </div>
    </aside>
  );
}

export function ScorePill({ score }: { score: number }) {
  const tier = score >= 0.7 ? "high" : score >= 0.4 ? "mid" : "low";
  return <span className={`score-pill ${tier}`}>{score.toFixed(2)}</span>;
}

export function AbstainBadge({ abstained }: { abstained: boolean }) {
  return (
    <span className={`abstain-badge ${abstained ? "yes" : "no"}`}>
      {abstained ? "Yes" : "No"}
    </span>
  );
}

export function StatTile({
  label,
  value,
  delta,
  sparkline,
}: {
  label: string;
  value: string | number;
  delta?: string;
  sparkline?: number[];
}) {
  return (
    <div className="stat-tile">
      <div className="stat-tile-label">{label}</div>
      <div className="stat-tile-value">{value}</div>
      {delta && <div className="stat-tile-delta">{delta}</div>}
      {sparkline && sparkline.length > 0 && (
        <div className="stat-tile-sparkline">
          {sparkline.map((v, i) => (
            <span key={i} style={{ height: `${Math.max(12, Math.min(100, v))}%` }} />
          ))}
        </div>
      )}
    </div>
  );
}

export function FilterPill({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      className={`filter-pill ${active ? "active" : ""}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

export function DistBar({ pct, range }: { pct: number; range: string }) {
  return (
    <div className="dist-bar-row">
      <span className="dist-bar-range">{range}</span>
      <div className="dist-bar-track">
        <div className="dist-bar-fill" style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} />
      </div>
      <span className="dist-bar-pct">{pct}%</span>
    </div>
  );
}
