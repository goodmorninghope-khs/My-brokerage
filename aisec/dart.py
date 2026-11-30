"""DART(전자공시) 연결. 표준 라이브러리만 씁니다.

- 공시 목록(list.json): 최근 N일 그 회사 공시 → 뉴스공시부가 웹 검색 대신 '공시 원본'을 근거로 씁니다.
- 사업보고서 전체 재무제표(fnlttSinglAcntAll): 연도별 매출·이익·자본·부채·현금흐름 → 대가 점검표(masters.py).
- 분기 보고서: 가장 최근 분기 실적을 전년 같은 분기와 비교.
- 배당(alotMatter): 보통주 주당 배당금, 배당금 총액.

키: 환경 변수 DART_API_KEY (opendart.fss.or.kr 에서 무료 발급). 없으면 DataUnavailable — 숫자를 지어내지 않고 '자료 없음'.
허용 도메인: opendart.fss.or.kr

계정 표와 배당 읽는 법은 sinkytiger/day-trader-skill-kr (MIT, krcommon/financials.py) 를 참고해 옮겼습니다.
"""
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from pathlib import Path

from .data import DataUnavailable, today_kst

BASE = "https://opendart.fss.or.kr/api/"
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache" / "dart"      # 큰 원본(회사 고유번호 표)은 git 에 올리지 않음
SLIM = ROOT / "data" / "dart"                  # 연도별 요약 숫자(작음)는 커밋해 매일 다시 받지 않음
FIRST_YEAR = 2015                              # DART 전체 재무제표가 있는 첫 사업연도
ANNUAL, Q3, HALF, Q1 = "11011", "11014", "11012", "11013"
REPORT_NAME = {ANNUAL: "사업보고서", Q3: "3분기보고서", HALF: "반기보고서", Q1: "1분기보고서"}
REPORT_QUARTER = {Q1: 1, HALF: 2, Q3: 3, ANNUAL: 4}

# 표준 계정(접두어 ifrs-full_ 등을 뗀 이름) → 항목. 표준 계정이 없으면 계정 이름으로 찾습니다.
ITEMS = {
    "revenue": (("IS", "CIS"), ("Revenue",), ("매출액", "영업수익", "수익(매출액)", "매출")),
    "op": (("IS", "CIS"), ("OperatingIncomeLoss",), ("영업이익", "영업이익(손실)")),
    "ni_parent": (("IS", "CIS"), ("ProfitLossAttributableToOwnersOfParent",), ()),
    "ni": (("IS", "CIS"), ("ProfitLoss",), ("당기순이익", "당기순이익(손실)")),
    "equity_parent": (("BS",), ("EquityAttributableToOwnersOfParent",), ()),
    "equity": (("BS",), ("Equity",), ("자본총계",)),
    "liabilities": (("BS",), ("Liabilities",), ("부채총계",)),
    "current_assets": (("BS",), ("CurrentAssets",), ("유동자산",)),
    "current_liabilities": (("BS",), ("CurrentLiabilities",), ("유동부채",)),
    "noncurrent_liabilities": (("BS",), ("NoncurrentLiabilities",), ("비유동부채",)),
    "inventories": (("BS",), ("Inventories",), ("재고자산",)),
    "ocf": (("CF",), ("CashFlowsFromUsedInOperatingActivities",), ("영업활동현금흐름", "영업활동으로인한현금흐름")),
    "capex": (("CF",), ("PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
                        "PurchaseOfPropertyPlantAndEquipment"), ("유형자산의취득",)),
}


def api_key() -> str | None:
    return (os.getenv("DART_API_KEY") or "").strip() or None


def _http(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "my-brokerage/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except (urllib.error.URLError, OSError) as e:
        raise DataUnavailable(f"DART 에 연결하지 못했습니다(허용 도메인 opendart.fss.or.kr 확인): {getattr(e, 'reason', e)}") from e


class Client:
    """transport 를 바꿔 끼우면 네트워크 없이 시험할 수 있습니다."""

    def __init__(self, key: str | None = None, transport=None, cache: Path = CACHE, slim: Path = SLIM,
                 sleep=time.sleep, today: date | None = None):
        self.key = key or api_key()
        if not self.key:
            raise DataUnavailable("DART_API_KEY 가 없습니다 → 공시·재무 '자료 없음'")
        self.transport, self.cache, self.slim, self.sleep = transport or _http, cache, slim, sleep
        self.today = today or today_kst()
        self._codes = None

    # ------------------------------------------------------------------ 기본 호출
    def _get(self, path: str, params: dict) -> bytes:
        q = urllib.parse.urlencode({"crtfc_key": self.key, **params})
        return self.transport(BASE + path + "?" + q)

    def _json(self, path: str, params: dict) -> dict:
        raw = self._get(path, params)
        try:
            doc = json.loads(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw)
        except ValueError as e:
            raise DataUnavailable("DART 응답이 JSON 이 아닙니다") from e
        st = str(doc.get("status"))
        if st not in ("000", "013"):          # 013 = 조회된 자료 없음
            raise DataUnavailable(f"DART 응답 {st}: {doc.get('message', '')}")
        return doc

    # ------------------------------------------------------------------ 회사 고유번호
    def corp(self, ticker: str) -> dict:
        if self._codes is None:
            path = self.cache / "corpcode.json"
            if path.exists():
                doc = json.loads(path.read_text(encoding="utf-8"))
                if (self.today - date.fromisoformat(doc["fetched"])).days < 30:
                    self._codes = doc["codes"]
            if self._codes is None:
                self._codes = parse_corp_zip(self._get("corpCode.xml", {}))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"fetched": self.today.isoformat(), "codes": self._codes}, ensure_ascii=False),
                                encoding="utf-8")
        info = self._codes.get(ticker)
        if not info:
            raise DataUnavailable(f"DART 에 {ticker} 상장사가 없습니다")
        return info

    # ------------------------------------------------------------------ 공시 목록
    def disclosures(self, ticker: str, days: int = 7) -> list[dict]:
        corp = self.corp(ticker)["corp_code"]
        start = self.today - timedelta(days=days)
        out, page, total = [], 1, 1
        while page <= min(total, 10):
            doc = self._json("list.json", {"corp_code": corp, "bgn_de": start.strftime("%Y%m%d"),
                                           "end_de": self.today.strftime("%Y%m%d"), "page_no": page, "page_count": 100})
            if str(doc.get("status")) == "013":
                break
            out += doc.get("list") or []
            total, page = int(doc.get("total_page") or 1), page + 1
        return sorted(out, key=lambda r: str(r.get("rcept_no")), reverse=True)

    # ------------------------------------------------------------------ 재무제표
    def statements(self, corp: str, year: int, reprt: str = ANNUAL) -> dict | None:
        for fs in ("CFS", "OFS"):             # 연결이 없으면 별도
            doc = self._json("fnlttSinglAcntAll.json", {"corp_code": corp, "bsns_year": year, "reprt_code": reprt, "fs_div": fs})
            if str(doc.get("status")) == "000" and doc.get("list"):
                return {"fs_div": fs, "rcept_no": doc["list"][0].get("rcept_no"), "list": doc["list"]}
            self.sleep(0.1)
        return None

    def dividend(self, corp: str, year: int) -> dict | None:
        doc = self._json("alotMatter.json", {"corp_code": corp, "bsns_year": year, "reprt_code": ANNUAL})
        if str(doc.get("status")) != "000":
            return None
        dps = total = 0.0
        for r in doc.get("list") or []:
            se = str(r.get("se") or "").replace(" ", "")
            v = num(r.get("thstrm"))
            if se.startswith("주당현금배당금") and str(r.get("stock_knd") or "") == "보통주":
                dps = v or 0.0
            elif se.startswith("현금배당금총액"):
                total = (v or 0.0) * 1e6       # 백만 원 단위
        return {"dps": dps, "total": total}

    def annual_history(self, ticker: str, years: int = 10) -> tuple[dict, list[dict]]:
        """(회사, [연도별 요약 숫자]) 오래된 해부터. 지난 해 숫자는 data/dart/<코드>.json 에 남겨 다시 받지 않습니다."""
        info = self.corp(ticker)
        corp = info["corp_code"]
        path = self.slim / f"{ticker}.json"
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        rows = {int(y): r for y, r in saved.get("years", {}).items()}
        last = self.today.year - 1
        changed = False
        for y in range(last, max(FIRST_YEAR, last - years + 1) - 1, -1):
            if y in rows:
                continue
            doc = self.statements(corp, y)
            if doc is None:
                if y == last:                 # 올해 사업보고서가 아직 안 나옴(보통 3월 말)
                    continue
                rows[y] = None
            else:
                r = year_row(doc["list"])
                div = self.dividend(corp, y)
                r.update({"year": y, "fs_div": doc["fs_div"], "rcept_no": doc["rcept_no"],
                          "dps": (div or {}).get("dps"), "div_total": (div or {}).get("total")})
                rows[y] = r
            changed = True
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"name": info["name"], "years": {str(y): r for y, r in sorted(rows.items())}},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
        return info, [r for y, r in sorted(rows.items()) if r and y >= last - years + 1]

    def latest_quarter(self, ticker: str) -> dict | None:
        """가장 최근 정기보고서(분기·반기·사업)의 그 분기 실적과 전년 같은 분기."""
        corp = self.corp(ticker)["corp_code"]
        y = self.today.year
        for year, reprt in ((y, Q3), (y, HALF), (y, Q1), (y - 1, ANNUAL), (y - 1, Q3)):
            doc = self.statements(corp, year, reprt)
            if doc:
                return quarter_row(doc["list"], year, reprt, doc)
        return None


# ---------------------------------------------------------------------- 순수 함수(시험 대상)
def num(v) -> float | None:
    s = str(v if v is not None else "").replace(",", "").strip()
    if s in ("", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_corp_zip(raw: bytes) -> dict:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            xml = z.read(z.namelist()[0])
    except (zipfile.BadZipFile, IndexError, KeyError) as e:
        raise DataUnavailable("DART 회사 고유번호 파일을 받지 못했습니다(키 확인)") from e
    out = {}
    for el in ET.fromstring(xml).iter("list"):
        sym = (el.findtext("stock_code") or "").strip()
        if sym:
            out[sym] = {"corp_code": (el.findtext("corp_code") or "").strip(), "name": (el.findtext("corp_name") or "").strip()}
    return out


def _base_id(account_id) -> str:
    a = str(account_id or "")
    for p in ("ifrs-full_", "ifrs_", "dart_"):
        if a.startswith(p):
            return a[len(p):]
    return a


def pick(rows: list[dict], item: str, col: str = "thstrm_amount") -> float | None:
    tables, ids, names = ITEMS[item]
    for sj in tables:
        for r in rows:
            if r.get("sj_div") == sj and _base_id(r.get("account_id")) in ids and num(r.get(col)) is not None:
                return num(r.get(col))
        for r in rows:
            if r.get("sj_div") == sj and str(r.get("account_nm") or "").replace(" ", "") in names and num(r.get(col)) is not None:
                return num(r.get(col))
    return None


def year_row(rows: list[dict], col: str = "thstrm_amount") -> dict:
    out = {k: pick(rows, k, col) for k in ITEMS}
    if out["ni_parent"] is None:
        out["ni_parent"] = out["ni"]
    if out["equity_parent"] is None:
        out["equity_parent"] = out["equity"]
    if out["capex"] is not None:
        out["capex"] = abs(out["capex"])
    return out


def quarter_row(rows: list[dict], year: int, reprt: str, doc: dict) -> dict:
    """분기 보고서의 손익계산서: thstrm_amount = 그 분기 3개월, frmtrm_q_amount = 전년 같은 분기 3개월.
    사업보고서는 1년치(전기 = frmtrm_amount)라 분기 숫자가 아니므로 '연간'으로 표시합니다."""
    items = ("revenue", "op", "ni_parent")
    pcol = "frmtrm_amount" if reprt == ANNUAL else "frmtrm_q_amount"
    cur = {k: pick(rows, k, "thstrm_amount") for k in items}
    prev = {k: pick(rows, k, pcol) for k in items}
    if cur["ni_parent"] is None:
        cur["ni_parent"], prev["ni_parent"] = pick(rows, "ni", "thstrm_amount"), pick(rows, "ni", pcol)
    yoy, change = {}, {}
    for k in items:
        c, p = cur[k], prev[k]
        yoy[k] = round((c / p - 1) * 100, 1) if c is not None and p is not None and c > 0 and p > 0 else None
        change[k] = ("-" if c is None or p is None else f"{yoy[k]:+.1f}%" if yoy[k] is not None
                     else "적자 전환" if p > 0 else "흑자 전환" if c > 0 else "적자 지속")
    return {"year": year, "report": REPORT_NAME[reprt], "period": "연간" if reprt == ANNUAL else f"{REPORT_QUARTER[reprt]}분기(3개월)",
            "fs_div": doc["fs_div"], "rcept_no": doc["rcept_no"], "current": cur, "year_ago": prev, "yoy_pct": yoy, "change": change}
