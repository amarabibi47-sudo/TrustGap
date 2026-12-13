"""TrustGap desktop visual theme."""

APP_NAME = "TRUSTGAP"
APP_SUBTITLE = "EMAIL SECURITY INTELLIGENCE"

COLORS = {
    "background": "#070910",
    "sidebar": "#0B101B",
    "surface": "#101827",
    "card": "#121D2D",
    "card_hover": "#1A2A40",
    "border": "#26364D",

    "primary": "#00E5FF",
    "primary_hover": "#00BFD6",

    "purple": "#A855F7",
    "pink": "#FF4D8D",

    "success": "#22D3A6",
    "warning": "#FFB84D",
    "danger": "#FF4D67",

    "text": "#F4F7FF",
    "muted": "#98A6BC",
    "dim": "#62718A",
}

FONT_FAMILY = "Segoe UI"

RISK_COLORS = {
    "Low": COLORS["success"],
    "Medium": COLORS["warning"],
    "High": COLORS["danger"],
    "low": COLORS["success"],
    "medium": COLORS["warning"],
    "high": COLORS["danger"],
}