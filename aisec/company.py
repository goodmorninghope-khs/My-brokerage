"""회사 기초 조사(DART): 자료 묶음에 '공시'와 '대가 점검표' 절을 붙입니다.

python -m aisec.company 005930      # 한 종목만 따로 보기 (대화 중 "삼성전자 대가 점검표 보여 줘")
"""
import sys
from datetime import timedelta

from . import dart, data, disclosures, masters


def research(ticker: str, client, price: float | None = None, days: int = 7, years: int = 10) -> dict:
    """{'disclosures': [...] | None, 'masters': {...} | None, 'quarter': {...} | None, 'errors': {...}}"""
    out = {"disclosures": None, "masters": None, "quarter": None, "errors": {}}
    if client is None:
        out["errors"] = {"disclosures": "DART_API_KEY 없음", "masters": "DART_API_KEY 없음"}
        return out
    try:
        out["disclosures"] = disclosures.classify(client.disclosures(ticker, days))
    except data.DataUnavailable as e:
        out["errors"]["disclosures"] = str(e)
    try:
        _, rows = client.annual_history(ticker, years)
        if len(rows) < 3:
            raise data.DataUnavailable(f"사업보고서가 {len(rows)}년치뿐이라 점검하지 않습니다")
        today = client.today
        mk = data.market_cap_on(ticker, today)
        if mk is not None:
            mk["price"] = price
        mk_start = data.market_cap_on(ticker, today - timedelta(days=365 * 5))
        out["masters"] = masters.check(rows, mk, mk_start)
    except data.DataUnavailable as e:
        out["errors"]["masters"] = str(e)
    try:
        out["quarter"] = client.latest_quarter(ticker)
    except data.DataUnavailable as e:
        out["errors"]["quarter"] = str(e)
    return out


def dossier_lines(res: dict, days: int = 7) -> list[str]:
    return ["", *disclosures.render(res["disclosures"], days, res["errors"].get("disclosures")),
            "", *masters.render(res["masters"], res["quarter"], res["errors"].get("masters"))]


def make_client():
    """키가 없으면 (None, 이유)."""
    try:
        return dart.Client(), None
    except data.DataUnavailable as e:
        return None, str(e)


def main(argv: list[str]) -> int:
    if not argv:
        print("사용법: python -m aisec.company <종목코드> [<종목코드> ...]", file=sys.stderr)
        return 1
    client, err = make_client()
    if client is None:
        print(err, file=sys.stderr)
        return 2
    for t in argv:
        print("\n".join([f"# {t}", *dossier_lines(research(t, client))]), end="\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
