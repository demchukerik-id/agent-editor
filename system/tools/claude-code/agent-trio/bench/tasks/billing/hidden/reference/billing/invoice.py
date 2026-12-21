from .catalog import CatalogError
from .money import allocate, fmt, pct

class InvoiceError(ValueError):
    pass

def build_invoice(catalog, lines, coupon=None):
    if not lines:
        raise InvoiceError("no lines")
    merged = {}
    for sku, qty in lines:
        if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
            raise InvoiceError("bad quantity for %s" % sku)
        try:
            catalog.item(sku)
        except CatalogError as e:
            raise InvoiceError(str(e))
        merged[sku] = merged.get(sku, 0) + qty
    rows = []
    for sku, qty in merged.items():
        it = catalog.item(sku)
        gross = it["price_cents"] * qty
        bulk = pct(gross, 1000) if qty >= 10 else 0
        rows.append({"sku": sku, "name": it["name"], "qty": qty, "unit_cents": it["price_cents"], "gross_cents": gross,
                     "bulk_discount_cents": bulk, "net1": gross - bulk})
    total1 = sum(r["net1"] for r in rows)
    disc, code = 0, None
    if coupon:
        c = catalog.coupon(coupon)
        code = str(coupon).upper()
        if c["type"] == "fixed":
            disc = min(c["cents"], total1)
        else:
            disc = pct(total1, c["bp"])
            if c.get("max_cents") is not None:
                disc = min(disc, c["max_cents"])
    shares = allocate(disc, [r["net1"] for r in rows])
    out = []
    for r, sh in zip(rows, shares):
        net = r["net1"] - sh
        out.append({"sku": r["sku"], "name": r["name"], "qty": r["qty"], "unit_cents": r["unit_cents"],
                    "gross_cents": r["gross_cents"], "bulk_discount_cents": r["bulk_discount_cents"],
                    "coupon_discount_cents": sh, "net_cents": net, "tax_cents": pct(net, catalog.tax_bp(r["sku"]))})
    return {"lines": out, "coupon": code, "subtotal_cents": sum(l["gross_cents"] for l in out),
            "bulk_discount_cents": sum(l["bulk_discount_cents"] for l in out), "coupon_discount_cents": disc,
            "tax_cents": sum(l["tax_cents"] for l in out),
            "total_cents": sum(l["net_cents"] + l["tax_cents"] for l in out)}

def render(inv, number=None, date=None):
    out = []
    if number:
        out.append("Invoice %s" % number)
    if date:
        out.append("Date %s" % date)
    for l in inv["lines"]:
        out.append("\t".join([l["sku"], l["name"], str(l["qty"]), fmt(l["net_cents"])]))
    out.append("Subtotal\t" + fmt(inv["subtotal_cents"]))
    if inv["bulk_discount_cents"] > 0:
        out.append("Bulk discount\t" + fmt(-inv["bulk_discount_cents"]))
    if inv["coupon_discount_cents"] > 0:
        out.append("Coupon %s\t%s" % (inv["coupon"], fmt(-inv["coupon_discount_cents"])))
    out.append("Tax\t" + fmt(inv["tax_cents"]))
    out.append("Total\t" + fmt(inv["total_cents"]))
    return "\n".join(out)
