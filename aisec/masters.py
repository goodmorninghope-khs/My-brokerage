"""대가 점검표: DART 사업보고서 숫자로 그레이엄 8개 · 버핏 7개 · 린치 6개 기준을 하나씩 잽니다.

숫자와 충족 여부는 모두 이 코드가 냅니다. 분석부는 "그 대가라면 이 숫자를 어떻게 볼까"만 풀어 씁니다.
매수·매도 신호가 아닙니다. 단타 셋업과 별개로 '이 회사를 오래 들고 가도 되는가'를 보는 장기 체력 점검입니다.

기준과 계산은 sinkytiger/day-trader-skill-kr 의 trader-kr-masters (MIT, Jake Schincariol · sinkytiger) 를 옮겼습니다.
"""


def won(x) -> str:
    if x is None:
        return "-"
    a = abs(x)
    if a >= 1e12:
        return f"{x / 1e12:.1f}조"
    if a >= 1e8:
        return f"{x / 1e8:,.0f}억"
    return f"{x:,.0f}"


def pct(x, nd: int = 1) -> str:
    return "-" if x is None else f"{100.0 * x:.{nd}f}%"


def ratio(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def cagr(a, b, years):
    if a is None or b is None or a <= 0 or b <= 0 or years <= 0:
        return None
    return (b / a) ** (1.0 / years) - 1.0


def avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def derive(rows: list[dict]) -> list[dict]:
    """연도별 숫자에 ROE·이익률·부채비율·유동비율·잉여현금흐름을 더합니다."""
    out = []
    for i, r in enumerate(rows):
        d = dict(r)
        prev = rows[i - 1] if i and rows[i - 1]["year"] == r["year"] - 1 else None
        eq = r.get("equity_parent")
        base = avg([eq, prev.get("equity_parent")]) if prev else eq
        d["roe"] = ratio(r.get("ni_parent"), base) if base and base > 0 else None
        d["op_margin"] = ratio(r.get("op"), r.get("revenue"))
        d["debt_ratio"] = ratio(r.get("liabilities"), r.get("equity")) if (r.get("equity") or 0) > 0 else None
        d["current_ratio"] = ratio(r.get("current_assets"), r.get("current_liabilities"))
        d["fcf"] = (r["ocf"] - r["capex"]) if r.get("ocf") is not None and r.get("capex") is not None else None
        out.append(d)
    return out


def crit(cid, label, value, rule, ok, note=""):
    return {"id": cid, "label": label, "value": value, "rule": rule, "ok": ok, "note": note}


def graham(rows: list[dict], mk: dict | None) -> list[dict]:
    last, n = rows[-1], len(rows)
    ni = [r.get("ni_parent") for r in rows]
    cap = (mk or {}).get("mktcap")
    out = []
    rev = last.get("revenue")
    out.append(crit("G1", "규모", f"매출 {won(rev)}원", "매출 1조 원 이상", None if rev is None else rev >= 1e12,
                    "원래 1971년 미국 매출 1억 달러"))
    cr = last.get("current_ratio")
    fin = "유동·비유동 구분이 없는 재무제표(금융업 등)" if last.get("current_assets") is None else ""
    out.append(crit("G2", "유동비율", "-" if cr is None else f"{cr:.2f}", "2.0 이상", None if cr is None else cr >= 2.0, fin))
    wc = (last["current_assets"] - last["current_liabilities"]) if cr is not None else None
    ncl = last.get("noncurrent_liabilities")
    out.append(crit("G3", "장기 부채", f"비유동부채 {won(ncl)} / 순유동자산 {won(wc)}", "비유동부채 <= 순유동자산",
                    None if wc is None or ncl is None else ncl <= wc, fin or "비유동부채 전체로 봐서 원래보다 엄격"))
    known = [x for x in ni if x is not None]
    losses = sum(1 for x in known if x <= 0)
    out.append(crit("G4", "이익 안정", f"{len(known)}년 중 적자 {losses}년", "자료 있는 모든 해 흑자(5년 이상)",
                    None if len(known) < 5 else losses == 0, "원래 10년. DART 자료는 2015년부터"))
    dps = [r.get("dps") for r in rows if r.get("dps") is not None]
    out.append(crit("G5", "배당 기록", f"{len(dps)}년 중 배당 {sum(1 for x in dps if x > 0)}년", "자료 있는 모든 해 현금배당(5년 이상)",
                    None if len(dps) < 5 else all(x > 0 for x in dps), "원래 20년"))
    g6, val = None, "-"
    if n >= 6 and all(x is not None for x in ni[:3] + ni[-3:]):
        a, b = avg(ni[:3]), avg(ni[-3:])
        val, g6 = f"첫 3년 평균 {won(a)} → 최근 3년 평균 {won(b)}", (a > 0 and b >= a * 4 / 3)
    out.append(crit("G6", "이익 성장", val, "최근 3년 평균 >= 첫 3년 평균 × 4/3", g6, f"자료 기간 {n}년"))
    e3 = avg(ni[-3:])
    per3 = ratio(cap, e3) if e3 and e3 > 0 else None
    out.append(crit("G7", "PER(3년 평균 이익)", "-" if per3 is None else f"{per3:.1f}", "15 이하",
                    None if per3 is None else per3 <= 15, "" if cap else "시가총액 자료 없음"))
    pbr = ratio(cap, last.get("equity_parent")) if (last.get("equity_parent") or 0) > 0 else None
    ok8 = None if pbr is None else (pbr <= 1.5 or (per3 is not None and per3 * pbr <= 22.5))
    out.append(crit("G8", "PBR", "-" if pbr is None else f"{pbr:.2f} (PER×PBR {'-' if per3 is None else f'{per3 * pbr:.1f}'})",
                    "1.5 이하, 또는 PER×PBR 22.5 이하", ok8))
    return out


def buffett(rows: list[dict], mk: dict | None, mk_start: dict | None) -> list[dict]:
    last = rows[-1]
    roe = [r.get("roe") for r in rows if r.get("roe") is not None]
    out = []
    a = avg(roe)
    out.append(crit("B1", "ROE 평균", f"{pct(a)} ({len(roe)}년)", "15% 이상", None if len(roe) < 3 else a >= 0.15,
                    "지배주주 순이익 / 평균 지배주주 자본"))
    lo = min(roe) if roe else None
    out.append(crit("B2", "ROE 가장 낮은 해", pct(lo), "10% 아래로 내려간 해 없음", None if len(roe) < 3 else lo >= 0.10))
    om = [r.get("op_margin") for r in rows]
    ok3, val = None, "-"
    if len(om) >= 6 and None not in om[:3] + om[-3:]:
        x, y = avg(om[:3]), avg(om[-3:])
        val, ok3 = f"첫 3년 {pct(x)} → 최근 3년 {pct(y)}", y >= x
    out.append(crit("B3", "영업이익률", val, "최근 3년 평균 >= 첫 3년 평균", ok3))
    dr = last.get("debt_ratio")
    out.append(crit("B4", "부채비율", pct(dr, 0), "100% 이하", None if dr is None else dr <= 1.0, "금융업은 높게 나옴"))
    fcf = [r.get("fcf") for r in rows if r.get("fcf") is not None]
    pos = sum(1 for x in fcf if x > 0)
    out.append(crit("B5", "잉여현금흐름", f"{len(fcf)}년 중 플러스 {pos}년", "80% 이상의 해에서 플러스",
                    None if len(fcf) < 3 else pos >= 0.8 * len(fcf), "영업활동현금흐름 - 유형자산 취득"))
    eqs = [(r["year"], r.get("equity_parent")) for r in rows if (r.get("equity_parent") or 0) > 0]
    g = cagr(eqs[0][1], eqs[-1][1], eqs[-1][0] - eqs[0][0]) if len(eqs) >= 2 else None
    out.append(crit("B6", "장부가치 성장", f"지배주주 자본 연 {pct(g)}", "연 10% 이상", None if g is None else g >= 0.10,
                    "증자·자사주 매입도 섞여 있음"))
    tail = rows[-5:]
    ok7, val = None, "-"
    if mk and mk_start and mk.get("mktcap") and mk_start.get("mktcap") and len(tail) == 5 \
            and all(r.get("ni_parent") is not None for r in tail):
        kept = sum(r["ni_parent"] - (r.get("div_total") or 0.0) for r in tail)
        rise = mk["mktcap"] - mk_start["mktcap"]
        val = f"유보이익 {won(kept)}, 시가총액 증가 {won(rise)} ({mk_start['date']} → {mk['date']})"
        ok7 = kept > 0 and rise >= kept
    out.append(crit("B7", "유보한 1원이 시가 1원 이상", val, "최근 5년 유보이익보다 시가총액이 더 늘었음", ok7))
    return out


def lynch_kind(rows: list[dict]):
    ni = [r.get("ni_parent") for r in rows]
    known = [x for x in ni if x is not None]
    flips = sum(1 for a, b in zip(known, known[1:]) if (a > 0) != (b > 0))
    if len(known) >= 2 and known[-2] <= 0 < known[-1]:
        return "회생(적자→흑자)", None, 0
    if flips >= 2:
        return f"경기순환·불규칙(흑자·적자 {flips}번 바뀜)", None, 0
    a = rows[-6] if len(rows) >= 6 else rows[0]
    n = rows[-1]["year"] - a["year"]
    g = cagr(a.get("ni_parent"), rows[-1].get("ni_parent"), n)
    if g is None:
        return "알 수 없음(적자가 섞임)", None, n
    for lo, word in ((0.20, "고성장"), (0.10, "우량 성장"), (0.0, "저성장")):
        if g >= lo:
            return f"{word}(순이익 {n}년 연 {pct(g)})", g, n
    return f"이익 감소(순이익 {n}년 연 {pct(g)})", g, n


def lynch(rows: list[dict], mk: dict | None):
    kind, g, gy = lynch_kind(rows)
    last = rows[-1]
    cap = (mk or {}).get("mktcap")
    per = ratio(cap, last.get("ni_parent")) if (last.get("ni_parent") or 0) > 0 else None
    out = []
    peg = per / (100.0 * g) if per is not None and g and g > 0 else None
    out.append(crit("L1", "PEG", "-" if peg is None else f"{peg:.2f} (PER {per:.1f} / 성장 {100 * g:.1f})", "1 이하",
                    None if peg is None else peg <= 1.0))
    dy = ratio(last.get("dps"), (mk or {}).get("price"))
    dpeg = (100.0 * (g + (dy or 0.0))) / per if per is not None and g is not None and g > 0 else None
    out.append(crit("L2", "(성장+배당)/PER", "-" if dpeg is None else f"{dpeg:.2f} (배당수익률 {pct(dy)})",
                    "1 이상(2면 아주 좋음)", None if dpeg is None else dpeg >= 1.0))
    t = rows[-6:] if len(rows) >= 6 else rows
    yrs = t[-1]["year"] - t[0]["year"]
    rg = cagr(t[0].get("revenue"), t[-1].get("revenue"), yrs)
    m0, m1 = t[0].get("op_margin"), t[-1].get("op_margin")
    ok3 = None if rg is None or m0 is None or m1 is None else (rg > 0 and m1 >= m0)
    out.append(crit("L3", "매출이 이익으로", f"매출 연 {pct(rg)}, 영업이익률 {pct(m0)} → {pct(m1)}",
                    f"매출 증가 + 영업이익률이 {yrs}년 전보다 낮지 않음", ok3))
    ok4, val = None, "재고 없음"
    if len(rows) >= 2 and rows[-2].get("inventories") and last.get("inventories") is not None:
        ig = last["inventories"] / rows[-2]["inventories"] - 1
        sg = ratio(last.get("revenue"), rows[-2].get("revenue"))
        sg = sg - 1 if sg is not None else None
        val, ok4 = f"재고 {pct(ig)}, 매출 {pct(sg)} (전년 대비)", None if sg is None else ig <= sg
    out.append(crit("L4", "재고", val, "재고 증가율 <= 매출 증가율", ok4))
    nl = ratio(last.get("noncurrent_liabilities"), last.get("equity")) if (last.get("equity") or 0) > 0 else None
    out.append(crit("L5", "부채", f"비유동부채/자본 {pct(nl, 0)}", "33% 이하", None if nl is None else nl <= 1 / 3))
    ni = [r.get("ni_parent") for r in rows[-6:]]
    ups = [b > a for a, b in zip(ni, ni[1:]) if a is not None and b is not None]
    out.append(crit("L6", "이익 꾸준히 증가", f"{len(ups)}번 중 {sum(ups)}번 증가", "최근 5번 중 4번 이상",
                    None if len(ups) < 5 else sum(ups) >= 4))
    return kind, out


def summary(cs: list[dict]) -> dict:
    return {"total": len(cs), "met": sum(c["ok"] is True for c in cs), "not_met": sum(c["ok"] is False for c in cs),
            "no_data": sum(c["ok"] is None for c in cs)}


def check(rows: list[dict], mk: dict | None, mk_start: dict | None) -> dict:
    rows = derive(rows)
    g, b = graham(rows, mk), buffett(rows, mk, mk_start)
    kind, l = lynch(rows, mk)
    return {"years": [r["year"] for r in rows], "graham": g, "buffett": b, "lynch": l, "lynch_kind": kind,
            "summary": {"그레이엄": summary(g), "버핏": summary(b), "린치": summary(l)}, "rows": rows}


def headline(res: dict) -> str:
    """'그레이엄 3/8 · 버핏 4/7 · 린치 2/6 (우량 성장)' 처럼 한 줄."""
    s = res["summary"]
    parts = [f"{k} {v['met']}/{v['total']}" + (f"(자료없음 {v['no_data']})" if v["no_data"] else "") for k, v in s.items()]
    return " · ".join(parts) + f" — 린치 유형: {res['lynch_kind']}"


def render(res: dict | None, quarter: dict | None = None, error: str | None = None) -> list[str]:
    head = "## 대가 점검표 (DART 사업보고서 · 코드가 계산. 매수·매도 신호가 아님)"
    if res is None:
        return [head, f"- 자료 없음: {error}"]
    mark = {True: "✓", False: "✗", None: "-"}
    lines = [head, f"- 요약: {headline(res)}", "",
             "| 연도 | 매출 | 영업이익 | 지배주주 순이익 | ROE | 부채비율 | 주당배당 |", "|---|---|---|---|---|---|---|"]
    for r in res["rows"][-5:]:
        lines.append(f"| {r['year']} | {won(r.get('revenue'))} | {won(r.get('op'))} | {won(r.get('ni_parent'))} | "
                     f"{pct(r.get('roe'))} | {pct(r.get('debt_ratio'), 0)} | {won(r.get('dps'))} |")
    for name, key in (("그레이엄", "graham"), ("버핏", "buffett"), ("린치", "lynch")):
        lines += ["", f"### {name}", "| 기준 | 값 | 기준값 | 충족 |", "|---|---|---|---|"]
        for c in res[key]:
            note = f" ({c['note']})" if c["note"] else ""
            lines.append(f"| {c['id']} {c['label']} | {c['value']}{note} | {c['rule']} | {mark[c['ok']]} |")
    if quarter:
        cur, prev, chg = quarter["current"], quarter["year_ago"], quarter["change"]
        lines += ["", f"### 최근 실적: {quarter['year']}년 {quarter['report']} · {quarter['period']} · "
                      f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={quarter['rcept_no']}",
                  "| 항목 | 이번 | 1년 전 같은 기간 | 증감 |", "|---|---|---|---|"]
        for k, label in (("revenue", "매출"), ("op", "영업이익"), ("ni_parent", "순이익")):
            lines.append(f"| {label} | {won(cur[k])} | {won(prev[k])} | {chg[k]} |")
    return lines
