from pathlib import Path

FRONTEND_SRC = Path(__file__).resolve().parent.parent / "frontend" / "src"


def test_foxy_design_tokens_and_layers_present():
    css = (FRONTEND_SRC / "index.css").read_text(encoding="utf-8")
    app = (FRONTEND_SRC / "App.tsx").read_text(encoding="utf-8")

    assert ".blob" in css, "index.css must define .blob background layers"
    assert ".grain" in css, "index.css must define .grain overlay"
    assert "oklch(" in css, "index.css must use oklch() color tokens"
    assert "grain" in app and "blob" in app, "App.tsx must render .blob and .grain background layers"


def test_foxy_auth_and_settings_present():
    css = (FRONTEND_SRC / "index.css").read_text(encoding="utf-8")
    app = (FRONTEND_SRC / "App.tsx").read_text(encoding="utf-8")
    pages = (FRONTEND_SRC / "pages" / "VapourPages.tsx").read_text(encoding="utf-8")

    assert ".settings-panel" in css, "index.css must define .settings-panel styles"
    assert "settings-panel" in pages and "VapourSettings" in app, "Settings panel must be rendered"
    assert "auth-glass-card" in css and "auth-glass-card" in pages, "Auth must use .auth-glass-card"


def test_vapour_tokens_and_primitives_present():
    css = (FRONTEND_SRC / "index.css").read_text(encoding="utf-8")
    primitives = FRONTEND_SRC / "components" / "VapourPrimitives.tsx"

    assert "--ground-light" in css, "index.css must define --ground-light"
    assert "--score-high" in css, "index.css must define --score-high"
    assert primitives.exists(), "VapourPrimitives.tsx must exist"
    text = primitives.read_text(encoding="utf-8")
    for name in [
        "BlobBackground",
        "GlassPill",
        "GlassCard",
        "NavBar",
        "InputBar",
        "MessageBubble",
        "SourceFan",
        "PreviewPane",
        "ScorePill",
        "AbstainBadge",
        "StatTile",
        "FilterPill",
        "DistBar",
    ]:
        assert f"export function {name}" in text or f"export const {name}" in text, f"Missing {name}"


def test_design_1_all_screens_present():
    css = (FRONTEND_SRC / "index.css").read_text(encoding="utf-8")
    pages = FRONTEND_SRC / "pages" / "VapourPages.tsx"

    assert pages.exists(), "pages/VapourPages.tsx must exist"
    pages_text = pages.read_text(encoding="utf-8")
    for screen in [
        "VapourWelcome",
        "VapourIntro",
        "VapourSignUp",
        "VapourSignIn",
        "VapourOtp",
        "VapourSettings",
        "AccountPages",
        "VapourDark",
        "VapourAdmin",
        "VapourEval",
    ]:
        assert f"export function {screen}" in pages_text, f"Missing {screen}"

    for cls in [".hero-unit", ".source-fan", ".preview-pane", ".otp-grid", ".admin-dark-ground"]:
        assert cls in css, f"Missing CSS class {cls}"

    app = (FRONTEND_SRC / "App.tsx").read_text(encoding="utf-8")
    for route in ['"/intro"', '"/signup"', '"/login"', '"/verify"', '"/chat"', '"/history"', '"/documents"', '"/settings"', '"/account"', '"/asta/admin/new"', '"/asta/admin/new/eval"']:
        assert route in app, f"Missing route {route} in App.tsx"


def test_guest_limit_text_size_and_role_settings():
    css = (FRONTEND_SRC / "index.css").read_text(encoding="utf-8")
    pages = (FRONTEND_SRC / "pages" / "VapourPages.tsx").read_text(encoding="utf-8")
    app = (FRONTEND_SRC / "App.tsx").read_text(encoding="utf-8")

    assert 'data-text-size="small"' in css and 'data-text-size="large"' in css
    assert "foxy_guest_msgs" in app
    assert "isAdmin" in pages and "isLoggedIn" in pages


def test_admin_eval_uses_live_api():
    pages = (FRONTEND_SRC / "pages" / "VapourPages.tsx").read_text(encoding="utf-8")
    assert "fetchAdminOverview" in pages, "VapourEval must fetch live overview"
    assert "fetchAdminLogs" in pages, "VapourEval must fetch live query logs"
    assert "Private internal salary sheet" not in pages, "Remove hardcoded sample eval rows"
