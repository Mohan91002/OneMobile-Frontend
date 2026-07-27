"""Product catalog for the OneMobile storefront.

The OneMobile backend order API is *catalog-agnostic* — a `PlaceOrderRequest`
carries `sku`, `brand`, `quantity` and `unitPrice`, so the storefront owns the
merchandising data. This module is that catalog: a curated, multi-brand set of
devices with SKUs that follow the backend's convention (e.g.
`IPHONE-15-PRO-256-BLK`). Prices are the authoritative `unitPrice` sent to the
Order Service at checkout.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


# --- Brand metadata (accent colour drives the generated device artwork/UI) ---
BRANDS: dict[str, dict[str, str]] = {
    "Apple":    {"accent": "#0071e3", "initial": "", "blurb": "iPhone"},
    "Samsung":  {"accent": "#1428a0", "initial": "S", "blurb": "Galaxy"},
    "Google":   {"accent": "#1a73e8", "initial": "G", "blurb": "Pixel"},
    "OnePlus":  {"accent": "#eb0029", "initial": "1", "blurb": "OnePlus"},
    "Xiaomi":   {"accent": "#ff6900", "initial": "Mi", "blurb": "Xiaomi"},
    "Nothing":  {"accent": "#111827", "initial": "•", "blurb": "Nothing Phone"},
    "Motorola": {"accent": "#00b0ca", "initial": "M", "blurb": "Motorola"},
}


@dataclass(frozen=True)
class Product:
    sku: str
    brand: str
    name: str
    storage_gb: int
    color: str
    color_hex: str          # device body colour for the generated artwork
    price: float            # authoritative unitPrice (USD)
    tagline: str
    description: str
    highlights: tuple[str, ...] = ()
    specs: dict[str, str] = field(default_factory=dict)
    rating: float = 4.6
    reviews: int = 0
    badge: str = ""         # "New", "Best seller", "Deal", ...
    category: str = "Smartphone"
    release_year: int = 2024
    image: str | None = None  # optional real photo URL/path; falls back to generated render

    @property
    def accent(self) -> str:
        return BRANDS.get(self.brand, {}).get("accent", "#0071e3")

    @property
    def storage_label(self) -> str:
        return f"{self.storage_gb // 1024} TB" if self.storage_gb >= 1024 else f"{self.storage_gb} GB"

    @property
    def slug(self) -> str:
        return self.sku.lower()


def _p(**kw) -> Product:
    return Product(**kw)


# ---------------------------------------------------------------------------
# Catalog data
# ---------------------------------------------------------------------------
PRODUCTS: list[Product] = [
    # ---- Apple ----
    _p(sku="IPHONE-15-PRO-256-BLK", brand="Apple", name="iPhone 15 Pro",
       storage_gb=256, color="Black Titanium", color_hex="#2b2b2f", price=1199.00,
       tagline="Titanium. So strong. So light. So Pro.",
       description="A17 Pro chip, a customizable Action button, and the most powerful "
                   "iPhone camera system yet — wrapped in aerospace-grade titanium.",
       highlights=("A17 Pro chip", "48MP main camera", "Action button", "USB-C"),
       specs={"Display": "6.1\" Super Retina XDR", "Chip": "A17 Pro", "Camera": "48MP + 12MP + 12MP",
              "Battery": "Up to 23 hrs video", "OS": "iOS 17"},
       rating=4.8, reviews=2143, badge="Best seller"),
    _p(sku="IPHONE-15-PRO-MAX-512-NAT", brand="Apple", name="iPhone 15 Pro Max",
       storage_gb=512, color="Natural Titanium", color_hex="#8f8a80", price=1499.00,
       tagline="The ultimate iPhone.",
       description="A larger 6.7-inch display and a 5x Telephoto camera for the longest "
                   "optical zoom ever on iPhone.",
       highlights=("A17 Pro chip", "5x Telephoto", "6.7\" display", "Titanium"),
       specs={"Display": "6.7\" Super Retina XDR", "Chip": "A17 Pro", "Camera": "48MP + 12MP + 12MP (5x)",
              "Battery": "Up to 29 hrs video", "OS": "iOS 17"},
       rating=4.9, reviews=1587, badge="New"),
    _p(sku="IPHONE-15-128-BLU", brand="Apple", name="iPhone 15",
       storage_gb=128, color="Blue", color_hex="#a7c4d6", price=799.00,
       tagline="Newphoria.",
       description="Dynamic Island, a 48MP main camera and USB-C, powered by the A16 Bionic chip.",
       highlights=("A16 Bionic", "Dynamic Island", "48MP camera", "USB-C"),
       specs={"Display": "6.1\" Super Retina XDR", "Chip": "A16 Bionic", "Camera": "48MP + 12MP",
              "Battery": "Up to 20 hrs video", "OS": "iOS 17"},
       rating=4.7, reviews=3320),

    # ---- Samsung ----
    _p(sku="SAMSUNG-S24-ULTRA-512-TIT", brand="Samsung", name="Galaxy S24 Ultra",
       storage_gb=512, color="Titanium Gray", color_hex="#6c6f75", price=1419.00,
       tagline="The new era of mobile AI.",
       description="A built-in S Pen, a 200MP camera and Galaxy AI features like Circle to "
                   "Search and Live Translate on a titanium frame.",
       highlights=("Galaxy AI", "200MP camera", "S Pen", "Snapdragon 8 Gen 3"),
       specs={"Display": "6.8\" QHD+ Dynamic AMOLED 2X", "Chip": "Snapdragon 8 Gen 3",
              "Camera": "200MP + 50MP + 12MP + 10MP", "Battery": "5000 mAh", "OS": "Android 14"},
       rating=4.8, reviews=1902, badge="Best seller"),
    _p(sku="SAMSUNG-S24-256-VIO", brand="Samsung", name="Galaxy S24",
       storage_gb=256, color="Cobalt Violet", color_hex="#8f8ad1", price=859.00,
       tagline="Galaxy AI is here.",
       description="A compact flagship with a brilliant flat display and Galaxy AI baked in.",
       highlights=("Galaxy AI", "50MP camera", "6.2\" 120Hz", "Compact flagship"),
       specs={"Display": "6.2\" FHD+ Dynamic AMOLED 2X", "Chip": "Snapdragon 8 Gen 3",
              "Camera": "50MP + 12MP + 10MP", "Battery": "4000 mAh", "OS": "Android 14"},
       rating=4.6, reviews=1104),
    _p(sku="SAMSUNG-ZFLIP5-256-MINT", brand="Samsung", name="Galaxy Z Flip5",
       storage_gb=256, color="Mint", color_hex="#a8d5ba", price=999.00,
       tagline="Flip the script.",
       description="A pocketable foldable with a large Flex Window so you can do more without "
                   "opening the phone.",
       highlights=("Foldable", "3.4\" Flex Window", "FlexCam", "Snapdragon 8 Gen 2"),
       specs={"Display": "6.7\" foldable FHD+", "Chip": "Snapdragon 8 Gen 2",
              "Camera": "12MP + 12MP", "Battery": "3700 mAh", "OS": "Android 13"},
       rating=4.5, reviews=642, badge="Deal"),

    # ---- Google ----
    _p(sku="PIXEL-8-PRO-256-BAY", brand="Google", name="Pixel 8 Pro",
       storage_gb=256, color="Bay", color_hex="#9fb8d6", price=999.00,
       tagline="The best of Google, now in your hand.",
       description="Powered by Google Tensor G3 with AI photo editing like Magic Editor and "
                   "Best Take, plus 7 years of updates.",
       highlights=("Tensor G3", "Magic Editor", "50MP triple camera", "7 yrs updates"),
       specs={"Display": "6.7\" LTPO OLED 120Hz", "Chip": "Google Tensor G3",
              "Camera": "50MP + 48MP + 48MP", "Battery": "5050 mAh", "OS": "Android 14"},
       rating=4.7, reviews=980, badge="New"),
    _p(sku="PIXEL-8-128-ROSE", brand="Google", name="Pixel 8",
       storage_gb=128, color="Rose", color_hex="#e7b6b0", price=699.00,
       tagline="Engineered by Google.",
       description="A compact Pixel with Tensor G3, a bright Actua display and helpful AI.",
       highlights=("Tensor G3", "Actua display", "50MP camera", "7 yrs updates"),
       specs={"Display": "6.2\" OLED 120Hz", "Chip": "Google Tensor G3",
              "Camera": "50MP + 12MP", "Battery": "4575 mAh", "OS": "Android 14"},
       rating=4.6, reviews=1210),

    # ---- OnePlus ----
    _p(sku="ONEPLUS-12-256-FLOWY", brand="OnePlus", name="OnePlus 12",
       storage_gb=256, color="Flowy Emerald", color_hex="#1f7a5a", price=799.00,
       tagline="Smooth beyond belief.",
       description="Snapdragon 8 Gen 3, a Hasselblad camera system and 100W SUPERVOOC "
                   "charging on a stunning 2K display.",
       highlights=("Snapdragon 8 Gen 3", "Hasselblad camera", "100W charging", "2K 120Hz"),
       specs={"Display": "6.82\" QHD+ 120Hz", "Chip": "Snapdragon 8 Gen 3",
              "Camera": "50MP + 64MP + 48MP", "Battery": "5400 mAh", "OS": "OxygenOS 14"},
       rating=4.6, reviews=734),
    _p(sku="ONEPLUS-NORD-4-128-GRN", brand="OnePlus", name="OnePlus Nord 4",
       storage_gb=128, color="Oasis Green", color_hex="#7fb77e", price=499.00,
       tagline="Metal never looked this good.",
       description="An all-metal mid-ranger with flagship-class charging and a smooth 120Hz "
                   "AMOLED display.",
       highlights=("Metal unibody", "100W charging", "120Hz AMOLED", "Snapdragon 7+ Gen 3"),
       specs={"Display": "6.74\" 1.5K 120Hz", "Chip": "Snapdragon 7+ Gen 3",
              "Camera": "50MP + 8MP", "Battery": "5500 mAh", "OS": "OxygenOS 14"},
       rating=4.4, reviews=311, badge="Deal"),

    # ---- Xiaomi ----
    _p(sku="XIAOMI-14-256-BLK", brand="Xiaomi", name="Xiaomi 14",
       storage_gb=256, color="Black", color_hex="#26262a", price=899.00,
       tagline="Leica optics, in your pocket.",
       description="A Leica-tuned triple camera and Snapdragon 8 Gen 3 in a compact, bright "
                   "flagship body.",
       highlights=("Leica optics", "Snapdragon 8 Gen 3", "90W charging", "1.5K 120Hz"),
       specs={"Display": "6.36\" 1.5K 120Hz", "Chip": "Snapdragon 8 Gen 3",
              "Camera": "50MP + 50MP + 50MP", "Battery": "4610 mAh", "OS": "HyperOS"},
       rating=4.5, reviews=456),
    _p(sku="XIAOMI-REDMI-13-128-BLU", brand="Xiaomi", name="Redmi Note 13", storage_gb=128,
       color="Ice Blue", color_hex="#bcd4e6", price=299.00,
       tagline="Everyday brilliance.",
       description="A 108MP camera and a crisp AMOLED display at a price that's hard to beat.",
       highlights=("108MP camera", "120Hz AMOLED", "5000 mAh", "33W charging"),
       specs={"Display": "6.67\" FHD+ 120Hz AMOLED", "Chip": "Snapdragon 685",
              "Camera": "108MP + 8MP + 2MP", "Battery": "5000 mAh", "OS": "HyperOS"},
       rating=4.3, reviews=1893, badge="Deal"),

    # ---- Nothing ----
    _p(sku="NOTHING-2A-256-BLK", brand="Nothing", name="Nothing Phone (2a)",
       storage_gb=256, color="Black", color_hex="#1b1b1f", price=349.00,
       tagline="Come to the bright side.",
       description="The signature Glyph Interface and a clean Nothing OS on a bold, "
                   "transparent design.",
       highlights=("Glyph Interface", "Dimensity 7200 Pro", "50MP dual camera", "120Hz AMOLED"),
       specs={"Display": "6.7\" FHD+ 120Hz AMOLED", "Chip": "Dimensity 7200 Pro",
              "Camera": "50MP + 50MP", "Battery": "5000 mAh", "OS": "Nothing OS 2.5"},
       rating=4.5, reviews=588, badge="New"),

    # ---- Motorola ----
    _p(sku="MOTO-EDGE-50-256-JUNGLE", brand="Motorola", name="Motorola Edge 50 Pro",
       storage_gb=256, color="Jungle Green", color_hex="#2f5d4a", price=599.00,
       tagline="Style meets speed.",
       description="A vegan-leather finish, a 50MP camera with 3x zoom and blistering 125W "
                   "charging.",
       highlights=("125W charging", "50MP + 3x zoom", "144Hz pOLED", "Vegan leather"),
       specs={"Display": "6.7\" 1.5K 144Hz pOLED", "Chip": "Snapdragon 7 Gen 3",
              "Camera": "50MP + 13MP + 10MP", "Battery": "4500 mAh", "OS": "Android 14"},
       rating=4.3, reviews=274),
    _p(sku="MOTO-G-POWER-128-SLATE", brand="Motorola", name="Moto G Power 5G",
       storage_gb=128, color="Slate", color_hex="#4a4f57", price=299.00,
       tagline="Power that lasts.",
       description="A big battery, a smooth 120Hz display and clean Android at a friendly price.",
       highlights=("2-day battery", "120Hz display", "5G", "Clean Android"),
       specs={"Display": "6.7\" FHD+ 120Hz", "Chip": "Dimensity 7020",
              "Camera": "50MP + 8MP", "Battery": "5000 mAh", "OS": "Android 14"},
       rating=4.2, reviews=511, badge="Deal"),
]


# ---------------------------------------------------------------------------
# Lookup / query helpers
# ---------------------------------------------------------------------------
_BY_SKU: dict[str, Product] = {p.sku: p for p in PRODUCTS}


def by_sku(sku: str) -> Product | None:
    return _BY_SKU.get(sku)


def all_products() -> list[Product]:
    return list(PRODUCTS)


def brands() -> list[str]:
    return list(BRANDS.keys())


def featured(limit: int = 4) -> list[Product]:
    ranked = sorted(PRODUCTS, key=lambda p: (p.badge != "Best seller", -p.rating, -p.reviews))
    return ranked[:limit]


def price_bounds() -> tuple[float, float]:
    prices = [p.price for p in PRODUCTS]
    return (min(prices), max(prices))


def query(
    *,
    brand: str | None = None,
    q: str | None = None,
    max_price: float | None = None,
    sort: str = "featured",
) -> list[Product]:
    """Filter + sort the catalog for the listing page."""
    items: Iterable[Product] = PRODUCTS

    if brand:
        items = (p for p in items if p.brand.lower() == brand.lower())
    if max_price is not None:
        items = (p for p in items if p.price <= max_price)
    if q:
        needle = q.strip().lower()
        items = (
            p for p in items
            if needle in p.name.lower()
            or needle in p.brand.lower()
            or needle in p.color.lower()
            or needle in p.tagline.lower()
        )

    result = list(items)
    sorters = {
        "featured": lambda p: (p.badge != "Best seller", -p.rating, -p.reviews),
        "price-asc": lambda p: p.price,
        "price-desc": lambda p: -p.price,
        "rating": lambda p: -p.rating,
        "name": lambda p: p.name.lower(),
    }
    result.sort(key=sorters.get(sort, sorters["featured"]))
    return result
