"""공시 알림: DART 공시 목록에 꼬리표를 붙입니다 (코드가 분류, 해석은 뉴스공시부).

- '!' 가격에 바로 닿는 공시: 잠정실적, 증자·사채, 합병·분할, 거래정지, 최대주주 변경, 대규모 수주 등
- '내부자' 임원·주요주주 보고: 사고판 뒤 내는 소유상황보고서, 5% 대량보유, 사기 전 거래계획보고서
- 나머지는 '일반'

꼬리표 목록은 sinkytiger/day-trader-skill-kr (MIT, krcommon/dart.py FLAGS, trader-kr-insider) 를 참고했습니다.
"""

HOT = ("잠정", "영업실적", "매출액또는손익구조", "유상증자", "무상증자", "전환사채", "신주인수권", "교환사채", "감자",
       "합병", "분할", "조회공시", "불성실공시", "최대주주", "매매거래정지", "거래정지", "관리종목", "상장폐지",
       "자기주식", "공개매수", "단일판매", "공급계약", "소송", "회생", "횡령", "배임", "현금ㆍ현물배당", "현금·현물배당")
INSIDER = ("임원ㆍ주요주주", "임원·주요주주", "주식등의대량보유", "대량보유상황", "거래계획")

VIEW = "https://dart.fss.or.kr/dsaf001/main.do?rcpNo="


def tag(report_nm: str) -> str:
    name = "".join(str(report_nm or "").split())
    if any(k in name for k in INSIDER):
        return "내부자"
    if any(k.replace(" ", "") in name for k in HOT):
        return "!"
    return "일반"


def classify(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        d = str(r.get("rcept_dt") or "")
        out.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d,
                    "title": " ".join(str(r.get("report_nm") or "").split()),
                    "filer": str(r.get("flr_nm") or ""), "tag": tag(r.get("report_nm")),
                    "url": VIEW + str(r.get("rcept_no") or "")})
    return out


def counts(items: list[dict]) -> dict:
    return {k: sum(1 for x in items if x["tag"] == k) for k in ("!", "내부자", "일반")}


def render(items: list[dict] | None, days: int, error: str | None = None) -> list[str]:
    """자료 묶음(dossier)에 넣을 절. 실패하면 이유 한 줄."""
    head = f"## 공시 (DART, 최근 {days}일 · 코드가 꼬리표를 붙임: ! 가격에 닿는 공시 / 내부자 임원·주요주주 보고)"
    if items is None:
        return [head, f"- 자료 없음: {error}"]
    if not items:
        return [head, f"- 최근 {days}일 새 공시 없음 (DART 조회 성공)"]
    lines = [head]
    for x in sorted(items, key=lambda x: {"!": 0, "내부자": 1}.get(x["tag"], 2)):
        lines.append(f"- [{x['tag']}] {x['date']} {x['title']} ({x['filer']}) {x['url']}")
    return lines


def brief_line(name: str, ticker: str, items: list[dict] | None) -> str | None:
    """결재 문서 '공시 알림' 절의 한 줄. 꼬리표 붙은 공시가 없으면 None."""
    if not items:
        return None
    hot = [x for x in items if x["tag"] in ("!", "내부자")]
    if not hot:
        return None
    shown = "; ".join(f"[{x['tag']}] {x['date'][5:]} {x['title']}" for x in hot[:3])
    more = f" 외 {len(hot) - 3}건" if len(hot) > 3 else ""
    return f"- {name}({ticker}): {shown}{more}"
