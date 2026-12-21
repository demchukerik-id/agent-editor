import json

class CatalogError(ValueError):
    pass

class Catalog:
    def __init__(self, data):
        self.items = data.get("items") or {}
        self.categories = data.get("categories") or {}
        self.coupons = {k.upper(): v for k, v in (data.get("coupons") or {}).items()}
        for sku, it in self.items.items():
            p = it.get("price_cents")
            if not isinstance(p, int) or isinstance(p, bool) or p < 0:
                raise CatalogError("bad price for %s" % sku)
            if it.get("category") not in self.categories:
                raise CatalogError("unknown category for %s" % sku)
        for code, c in self.coupons.items():
            if c.get("type") not in ("fixed", "percent"):
                raise CatalogError("bad coupon type for %s" % code)

    @classmethod
    def load(cls, path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise CatalogError("cannot load catalog: %s" % e)
        if not isinstance(data, dict):
            raise CatalogError("catalog must be an object")
        return cls(data)

    def item(self, sku):
        if sku not in self.items:
            raise CatalogError("unknown sku %s" % sku)
        return self.items[sku]

    def tax_bp(self, sku):
        return self.categories[self.item(sku)["category"]]["tax_bp"]

    def coupon(self, code):
        c = self.coupons.get(str(code).upper())
        if c is None:
            raise CatalogError("unknown coupon %s" % code)
        return c
