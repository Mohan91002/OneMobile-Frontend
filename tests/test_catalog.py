"""Unit tests for the owned product catalog (app/catalog.py)."""
from app import catalog

SKU = "IPHONE-15-PRO-256-BLK"


def test_by_sku_found_and_missing():
    p = catalog.by_sku(SKU)
    assert p is not None and p.brand == "Apple"
    assert catalog.by_sku("DOES-NOT-EXIST") is None


def test_all_products_and_brands_nonempty():
    assert len(catalog.all_products()) >= 10
    brands = catalog.brands()
    assert "Apple" in brands and "Samsung" in brands


def test_query_filters_by_brand():
    results = catalog.query(brand="Apple")
    assert results and all(p.brand == "Apple" for p in results)


def test_query_search_matches_name_or_brand():
    results = catalog.query(q="pixel")
    assert results and all("pixel" in (p.name + p.brand).lower() for p in results)


def test_query_max_price_caps_results():
    results = catalog.query(max_price=400)
    assert results and all(p.price <= 400 for p in results)


def test_query_sort_price_ascending():
    prices = [p.price for p in catalog.query(sort="price-asc")]
    assert prices == sorted(prices)


def test_query_sort_price_descending():
    prices = [p.price for p in catalog.query(sort="price-desc")]
    assert prices == sorted(prices, reverse=True)


def test_featured_respects_limit():
    assert len(catalog.featured(4)) == 4
    assert len(catalog.featured(2)) == 2


def test_price_bounds_ordered():
    low, high = catalog.price_bounds()
    assert 0 < low < high


def test_product_derived_fields():
    p = catalog.by_sku(SKU)
    assert p.slug == SKU.lower()
    assert p.storage_label.endswith("GB") or p.storage_label.endswith("TB")
    assert p.accent.startswith("#")
