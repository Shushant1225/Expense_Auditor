"""Phase 4: compare the 3 models on representative tasks. Run: python compare_models.py  (needs API keys set)
Writes model_comparison.md (latency, tokens, cost, schema validity, field accuracy) for the report."""
import asyncio, json, re, time
import app

SAMPLES = [
    ("clean invoice", "Invoice No: CM-101\nVendor: Cafe Mocha\nDate: 2026-01-03\nTotal: Rs 840\nCurrency: INR\nItems: team lunch",
     dict(vendor="cafe mocha", invoice_no="cm-101", date="2026-01-03", amount=840.0, category="meals")),
    ("messy travel text", "Booked IndiGo flight Ludhiana-Mumbai, ticket ref 6E-4471, travelled 12 Feb 2026, fare Rs 12,450 incl. taxes. Paid by card.",
     dict(vendor="indigo", invoice_no="6e-4471", date="2026-02-12", amount=12450.0, category="travel")),
    ("incomplete (must not invent)", "Bought stationery for office, Rs 600",
     dict(vendor="", invoice_no="", date="", amount=600.0, category="office")),
]

async def main():
    rows = []
    for m in app.MODELS:
        for name, text, exp in SAMPLES:
            req, valid, score, err = f"cmp-{m}-{name[:5]}", "no", 0, ""
            t0 = time.time()
            try:
                raw = await app.call(m, app.SYSTEM, f"<untrusted_document>\n{text}\n</untrusted_document>", req)
                e = app.Ext.model_validate(json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()))
                valid = "yes"
                score = sum(app.norm(getattr(e, f)) == app.norm(exp[f]) for f in app.REQUIRED)
            except Exception as ex:
                err = str(ex)[:60]
            lat = time.time() - t0
            c = app.db(); r = c.execute("SELECT COALESCE(SUM(tokens_in),0) a, COALESCE(SUM(tokens_out),0) b, COALESCE(SUM(cost),0) c FROM audit WHERE req=? AND stage='llm_call' AND result='ok'", (req,)).fetchone(); c.close()
            rows.append(f"| {m} ({app.MODELS[m]['name']}) | {name} | {lat:.2f}s | {r['a']}/{r['b']} | ${r['c']:.6f} | {valid} | {score}/5 | {err} |")
    out = "| Model | Task | Latency | Tokens in/out | Cost | Valid JSON | Field accuracy | Error |\n|---|---|---|---|---|---|---|---|\n" + "\n".join(rows)
    open("model_comparison.md", "w").write(out); print(out)

asyncio.run(main())
