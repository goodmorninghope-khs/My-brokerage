"""DART 연결·공시 꼬리표·대가 점검표 시험. 네트워크 없이 가짜 DART 로 돌립니다.
아래 숫자는 모두 시험용 합성 숫자이며 실제 회사 공시가 아닙니다."""
import io
import json
import urllib.parse
import zipfile
from datetime import date

import pytest

from aisec import brief, company, dart, disclosures, masters
from aisec.data import DataUnavailable

CORP = "00000001"


def _corp_zip() -> bytes:
    xml = ("<result><list><corp_code>%s</corp_code><corp_name>합성전자</corp_name><stock_code>999990</stock_code></list>"
           "<list><corp_code>00000002</corp_code><corp_name>비상장</corp_name><stock_code> </stock_code></list></result>" % CORP)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("CORPCODE.xml", xml)
    return buf.getvalue()


def _fs(year: int) -> list[dict]:
    k = year - 2015                         # 해마다 10%씩 커지는 합성 회사
    g = 1.1 ** k
    def row(sj, aid, nm, v, prev=None, q=None):
        return {"sj_div": sj, "account_id": aid, "account_nm": nm, "thstrm_amount": f"{v:,.0f}",
                "frmtrm_amount": "" if prev is None else f"{prev:,.0f}", "frmtrm_q_amount": "" if q is None else f"{q:,.0f}",
                "rcept_no": f"{year + 1}0315000001"}
    return [
        row("IS", "ifrs-full_Revenue", "매출액", 2e12 * g),
        row("IS", "dart_OperatingIncomeLoss", "영업이익", 3e11 * g),
        row("IS", "ifrs-full_ProfitLossAttributableToOwnersOfParent", "지배기업 소유주", 2e11 * g),
        row("BS", "ifrs-full_EquityAttributableToOwnersOfParent", "지배기업 소유주지분", 1e12 * g),
        row("BS", "ifrs-full_Equity", "자본총계", 1.05e12 * g),
        row("BS", "ifrs-full_Liabilities", "부채총계", 4e11 * g),
        row("BS", "ifrs-full_CurrentAssets", "유동자산", 9e11 * g),
        row("BS", "ifrs-full_CurrentLiabilities", "유동부채", 3e11 * g),
        row("BS", "ifrs-full_NoncurrentLiabilities", "비유동부채", 1e11 * g),
        row("BS", "ifrs-full_Inventories", "재고자산", 2e11 * g),
        row("CF", "ifrs-full_CashFlowsFromUsedInOperatingActivities", "영업활동현금흐름", 3e11 * g),
        row("CF", "ifrs-full_PurchaseOfPropertyPlantAndEquipment", "유형자산의 취득", -1e11 * g),
    ]


def _q3() -> list[dict]:
    return [{"sj_div": "IS", "account_id": "ifrs-full_Revenue", "account_nm": "매출액", "thstrm_amount": "600",
             "frmtrm_q_amount": "500", "frmtrm_amount": "", "rcept_no": "20261114000001"},
            {"sj_div": "IS", "account_id": "dart_OperatingIncomeLoss", "account_nm": "영업이익", "thstrm_amount": "90",
             "frmtrm_q_amount": "100", "rcept_no": "20261114000001"},
            {"sj_div": "IS", "account_id": "ifrs-full_ProfitLoss", "account_nm": "당기순이익", "thstrm_amount": "-5",
             "frmtrm_q_amount": "40", "rcept_no": "20261114000001"}]


class FakeDart:
    def __init__(self):
        self.calls = []

    def __call__(self, url: str) -> bytes:
        path = url.split("/api/")[1].split("?")[0]
        q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
        self.calls.append((path, q))
        if path == "corpCode.xml":
            return _corp_zip()
        if path == "list.json":
            return json.dumps({"status": "000", "total_page": 1, "list": [
                {"rcept_dt": "20261127", "report_nm": "임원ㆍ주요주주특정증권등소유상황보고서", "flr_nm": "홍길동", "rcept_no": "20261127000111"},
                {"rcept_dt": "20261128", "report_nm": "연결재무제표기준영업(잠정)실적(공정공시)", "flr_nm": "합성전자", "rcept_no": "20261128000222"},
                {"rcept_dt": "20261126", "report_nm": "기업설명회(IR)개최(안내공시)", "flr_nm": "합성전자", "rcept_no": "20261126000333"},
            ]}).encode()
        if path == "fnlttSinglAcntAll.json":
            y, r = int(q["bsns_year"]), q["reprt_code"]
            if q["fs_div"] == "CFS" and r == dart.ANNUAL and 2015 <= y <= 2025:
                return json.dumps({"status": "000", "list": _fs(y)}).encode()
            if q["fs_div"] == "CFS" and r == dart.Q3 and y == 2026:
                return json.dumps({"status": "000", "list": _q3()}).encode()
            return json.dumps({"status": "013", "message": "조회된 데이타가 없습니다."}).encode()
        if path == "alotMatter.json":
            return json.dumps({"status": "000", "list": [
                {"se": "주당 현금배당금(원)", "stock_knd": "보통주", "thstrm": "1,000"},
                {"se": "현금배당금총액(백만원)", "thstrm": "50,000"}]}).encode()
        raise AssertionError(url)


@pytest.fixture
def client(tmp_path):
    return dart.Client(key="TEST", transport=FakeDart(), cache=tmp_path / "cache", slim=tmp_path / "slim",
                       sleep=lambda s: None, today=date(2026, 11, 30))


def test_no_key_means_no_data(monkeypatch):
    monkeypatch.delenv("DART_API_KEY", raising=False)
    with pytest.raises(DataUnavailable):
        dart.Client()
    c, err = company.make_client()
    assert c is None and "DART_API_KEY" in err
    res = company.research("999990", None)
    assert res["disclosures"] is None and res["masters"] is None
    text = "\n".join(company.dossier_lines(res))
    assert "자료 없음" in text                           # 지어내지 않고 '자료 없음'


def test_disclosure_tags(client):
    items = disclosures.classify(client.disclosures("999990", 7))
    tag = lambda head: next(x["tag"] for x in items if x["title"].startswith(head))
    assert tag("임원ㆍ주요주주") == "내부자"
    assert tag("연결재무제표기준영업(잠정)") == "!"
    assert tag("기업설명회") == "일반"
    assert items[0]["url"].endswith("rcpNo=20261128000222")   # 최신 먼저
    assert disclosures.counts(items) == {"!": 1, "내부자": 1, "일반": 1}
    assert "합성" in disclosures.brief_line("합성전자", "999990", items)


def test_unknown_ticker(client):
    with pytest.raises(DataUnavailable):
        client.disclosures("123450")


def test_annual_history_is_cached(client):
    info, rows = client.annual_history("999990", years=10)
    assert info["name"] == "합성전자" and [r["year"] for r in rows] == list(range(2016, 2026))
    assert rows[-1]["capex"] > 0 and rows[-1]["dps"] == 1000 and rows[-1]["div_total"] == 5e10
    n = len(client.transport.calls)
    client.annual_history("999990", years=10)          # 두 번째는 저장된 요약에서
    assert len(client.transport.calls) == n


def test_latest_quarter_yoy(client):
    q = client.latest_quarter("999990")
    assert q["report"] == "3분기보고서" and q["period"].startswith("3분기")
    assert q["yoy_pct"]["revenue"] == 20.0 and q["yoy_pct"]["op"] == -10.0
    assert q["yoy_pct"]["ni_parent"] is None and q["change"]["ni_parent"] == "적자 전환"   # 적자 전환은 % 로 쓰지 않음


def test_masters_numbers(client):
    _, rows = client.annual_history("999990", years=10)
    mk = {"mktcap": 2.0e12, "price": 50000, "date": "2026-11-27"}
    res = masters.check(rows, mk, {"mktcap": 1.0e12, "date": "2021-11-26"})
    g = {c["id"]: c for c in res["graham"]}
    assert g["G1"]["ok"] is True                         # 매출 1조 이상
    assert g["G2"]["ok"] is True                         # 유동비율 3.0
    assert g["G4"]["ok"] is True and g["G5"]["ok"] is True
    b = {c["id"]: c for c in res["buffett"]}
    assert b["B4"]["ok"] is True                         # 부채비율 약 38%
    assert res["lynch_kind"].startswith("저성장") or res["lynch_kind"].startswith("우량 성장")
    s = res["summary"]["그레이엄"]
    assert s["total"] == 8 and s["met"] + s["not_met"] + s["no_data"] == 8
    text = "\n".join(masters.render(res, client.latest_quarter("999990")))
    assert "그레이엄" in text and "3분기보고서" in text and "✓" in text


def test_masters_without_market_cap():
    rows = [{"year": y, "revenue": 1e12, "op": 1e11, "ni_parent": 5e10, "equity_parent": 5e11, "equity": 5e11,
             "liabilities": 2e11, "current_assets": 3e11, "current_liabilities": 1e11, "noncurrent_liabilities": 1e11,
             "inventories": 1e11, "ocf": 1e11, "capex": 5e10, "dps": 100, "div_total": 1e9} for y in range(2019, 2026)]
    res = masters.check(rows, None, None)
    g = {c["id"]: c for c in res["graham"]}
    assert g["G7"]["ok"] is None and g["G8"]["ok"] is None   # 시가총액이 없으면 판정하지 않음


def test_brief_company_section():
    comp = {"days": 7, "tickers": {"999990": {"name": "합성전자", "disclosures": [
        {"date": "2026-11-28", "title": "영업(잠정)실적", "filer": "합성전자", "tag": "!", "url": "u"}],
        "counts": {"!": 1, "내부자": 0, "일반": 0}, "masters": "그레이엄 5/8 · 버핏 4/7 · 린치 3/6"}}}
    lines = brief.company_section(comp)
    assert any("[!] 2026-11-28" in ln for ln in lines) and any("그레이엄 5/8" in ln for ln in lines)
    assert brief.company_section({"error": "DART_API_KEY 가 없습니다"})[1].startswith("- 자료 없음")
