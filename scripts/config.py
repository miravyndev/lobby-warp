"""Shared constants for the Lobby WARP publisher."""

REPO = "miravyndev/lobby-warp"
BRAND = "The Lobby | لابی"
RAW_BASE = "https://raw.githubusercontent.com/miravyndev/lobby-warp/main"
PAGES_URL = "https://miravyndev.github.io/lobby-warp/"

WARP_PORT = 2408
# Cloudflare WARP's public WireGuard peer key (used only if wgcf registration
# does not return one in the generated profile).
WARP_PUBLIC_KEY = "bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo="

# Edge ranges known to accept WARP WireGuard on port 2408. Every run also
# samples the current Cloudflare IPv4 list for additional candidates.
WARP_RANGES = [
    "162.159.192.0/24",
    "162.159.193.0/24",
    "162.159.195.0/24",
    "162.159.204.0/24",
    "188.114.96.0/24",
    "188.114.97.0/24",
    "188.114.98.0/24",
    "188.114.99.0/24",
]
CF_IPV4_URL = "https://www.cloudflare.com/ips-v4"
TRACE_URL = "https://cloudflare.com/cdn-cgi/trace"
PROBE_URL = "http://cp.cloudflare.com/generate_204"
URLTEST_URL = "https://www.gstatic.com/generate_204"

HOSTS_PER_WARP_RANGE = 24
GENERAL_SAMPLES = 48
TRACE_WORKERS = 24
TRACE_TIMEOUT = 4
TUNNEL_WORKERS = 6
# A scan run from one country usually reaches a single colo, so per-colo caps
# are set high enough that such a scan still fills the published list.
MAX_PER_COLO_TEST = 10
MAX_TESTED = 18
MAX_PUBLISHED = 12
MAX_PER_COLO_PUBLISHED = 12
TUNNEL_PROBE_TIMEOUT = 8

# The Iranian streaming variant routes these domains outside the tunnel
# (DIRECT) so an Iranian connection keeps the local IP those services want.
IR_STREAM_DOMAINS = [
    "filimo.com",
    "filimo.ir",
    "namava.ir",
    "gapfilm.ir",
]

# Domains that serve YouTube's ad requests and trackers. YouTube also inserts
# ads from its own domains server-side, so this only removes what is fetched
# from third-party ad hosts.
YOUTUBE_ADS_DOMAINS = [
    "doubleclick.net",
    "googleadservices.com",
    "googlesyndication.com",
    "googletagservices.com",
    "adservice.google.com",
    "ads.youtube.com",
]

VARIANTS = [
    {
        "id": "lobby",
        "mode": "plain",
        "title_fa": "ساب اصلی",
        "title_en": "Main subscription",
        "desc_fa": "همه اندپوینت‌های تمیز و تست‌شده، با انتخاب خودکار سریع‌ترین.",
        "desc_en": "Every clean, tunnel-tested endpoint with automatic fastest selection.",
    },
    {
        "id": "lobby-ir-stream",
        "mode": "ir-stream",
        "title_fa": "پخش ایرانی مستقیم",
        "title_en": "Iran streaming direct",
        "desc_fa": "فیلیمو، نماوا و گپ‌فیلم مستقیم از اینترنت خودتان؛ بقیه ترافیک از تونل.",
        "desc_en": "Filimo, Namava and Gap Film stay direct; everything else goes through the tunnel.",
    },
    {
        "id": "lobby-youtube-noads",
        "mode": "youtube-noads",
        "title_fa": "یوتیوب بدون تبلیغ",
        "title_en": "YouTube no-ads",
        "desc_fa": "دامنه‌های تبلیغاتی گوگل و یوتیوب مسدود می‌شوند؛ تبلیغ‌های سمت سرور حذف نمی‌شوند.",
        "desc_en": "Blocks Google/YouTube ad hosts at DNS level; server-side ads remain.",
    },
    {
        "id": "lobby-max",
        "mode": "max",
        "title_fa": "ترکیبی (ایران + بدون تبلیغ)",
        "title_en": "Max (Iran direct + no-ads)",
        "desc_fa": "هر دو قابلیت با هم در یک سابکریپشن.",
        "desc_en": "Both rule sets combined in one subscription.",
    },
]
