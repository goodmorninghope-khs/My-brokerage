# 나의 AI 증권사

나만을 위한 증권사.

강의 대신 직접 짓는 'AI 6부서 증권사'. 매일 아침 AI 부서들이 관심종목을 분석하고 회의한 뒤,
결재 문서 한 장을 올립니다. 대표(나)는 읽고 **승인/보류**만 합니다.

## 회사 조직도

원칙은 하나입니다. **숫자는 코드가 정하고, 해석은 AI가 합니다.** 손절가를 AI에게 물으면 날마다 답이 바뀝니다.
"감정 제로"는 규칙을 코드로 박아 둘 때만 지켜집니다.

| 부서 | 누가 | 파일 | 하는 일 |
|---|---|---|---|
| 1. 스크리닝부 (SCAN) | 코드 | `aisec/setups.py` | 관심종목+시총 상위 20에서 5가지 셋업(돌파·눌림목·모멘텀·추세지속·반전) 판별 |
| 2. 분석부 (VERIFY) | AI | `.claude/agents/analysis-desk.md` | 셋업이 진짜인지 차트·실적·수급·백테스트로 검증 |
| 3. 마켓부 (REGIME) | 코드+AI | `aisec/market.py`, `market-desk.md` | 코스피 국면 판정, 오늘의 공격/중립/방어 태세 |
| 4. 리스크관리부 (GUARD) | 코드 | `aisec/risk.py` | 5기준(투자비중·총노출·손익비·최대손실·변동성) 통과/차단. **AI가 못 뒤집음** |
| 5. 운용부 (PLAN) | 코드 | `aisec/plan.py` | 진입 구간·손절가(-5%)·익절가(+10% 절반, +15% 나머지)·무효화 조건·손익비 |
| 6. 자가학습부 (LEARN) | 코드 | `aisec/backtest.py`, `aisec/review.py` | 3년 백테스트(승률·손익비·최대낙폭), 지난 계획 채점 |
| + 뉴스공시부 | 코드+AI | `aisec/disclosures.py`, `news-desk.md` | DART 공시 7일치에 코드가 꼬리표(! 가격에 닿는 공시 · 내부자 보고), AI는 뉴스와 함께 해석 |
| + 기업분석(장기 체력) | 코드 | `aisec/dart.py`, `aisec/masters.py` | DART 사업보고서 10년치로 그레이엄 8 · 버핏 7 · 린치 6 기준 점검, 최근 분기 실적 전년 대비 |
| + 반대편부 | AI | `redteam-desk.md` | 사면 안 되는 이유를 일부러 찾음 |
| 투자위원장 | AI | `.claude/skills/morning-brief` | 회의 진행, 결재 카드 작성 |

규칙은 `config.yaml` 한 파일에 있습니다. 관심종목, 시총 상위 몇 위까지 볼지, 손익비, 리스크 5기준 숫자, **본인 투자금(capital)**을 여기서 고칩니다.

## 처음 한 번만 할 일

1. **네트워크 열기** (Claude Code 클라우드 환경 설정 → Network access → Allowed domains)
   - `fchart.stock.naver.com`: 일봉 주가 (필수)
   - `data.krx.co.kr`: 시가총액 상위 20 순위, 수급, PER (없으면 관심종목 6개만 분석)
2. **DART 키 받기** (opendart.fss.or.kr → 인증키 신청, 무료·즉시) → 환경 변수 `DART_API_KEY` 등록,
   허용 도메인에 `opendart.fss.or.kr` 추가. 없으면 공시·대가 점검표 절이 '자료 없음'이 되고 나머지는 그대로 돕니다.
3. **KRX 무료 회원가입** (data.krx.co.kr), 환경 변수 `KRX_ID`, `KRX_PW` 등록
   (클라우드 환경 설정의 Environment variables). 없으면 수급·재무 부서는 "자료 없음"으로 보고합니다.
4. 동작 확인: `python -m pytest -q`, 그다음 `python -m aisec.cli`

## 매일 아침

Claude Code에 "아침 브리핑 해 줘". 예약 실행(Routine)으로 평일 07:30에 자동으로 돌게 할 수 있습니다.
결과는 `reports/<날짜>.md`.

## 회사 한 곳만 보기

`python -m aisec.company 005930` → 최근 7일 공시(꼬리표), 대가 점검표(그레이엄·버핏·린치), 최근 분기 실적.
Claude Code 에 "삼성전자 대가 점검표 보여 줘"라고 해도 됩니다.

## 참고한 공개 스킬 (2026-11-30 반영)

| 스킬 | 가져온 것 | 안 가져온 것과 이유 |
|---|---|---|
| [sinkytiger/day-trader-skill-kr](https://github.com/sinkytiger/day-trader-skill-kr) (MIT) | 대가 점검표 기준과 계산, DART 계정 읽는 법, 공시 꼬리표 | 장중 단타(5분봉)·토스증권 시세·한국투자 모의 주문 — 우리는 일봉 스윙이고 신한 수동 주문 |
| [jjlabsio/korea-stock-mcp](https://github.com/jjlabsio/korea-stock-mcp) (ISC) | DART 공시 목록·재무제표를 근거로 쓰는 흐름 | MCP 서버 자체 — 아침 예약 실행은 MCP 없이 돌아야 해서 같은 일을 파이썬(`aisec/dart.py`)으로 |
| [NomaDamas/k-skill](https://github.com/NomaDamas/k-skill) korean-stock-search | — | 제3자 프록시를 거쳐 매일 자동 수집하는 용도는 맞지 않음. 대화 중 가벼운 조회에는 Claude 의 k-skill 을 그대로 쓰면 됨 |

## 모의투자

결재 카드를 보고 "삼성전자 승인"이라고 말하면 가상 매수가 장부(`paper/ledger.json`)에 올라갑니다.
다음 날 시가가 진입 구간 안이어야 체결되고, 이후엔 손절·목표 규칙대로만 청산됩니다. 성적표: `reports/paper.md`.

## 작은 성공 체크리스트 → [MILESTONES.md](MILESTONES.md)

## 로드맵 (광고 커리큘럼과 대응)

- [x] 1주차: 증권사를 세운다 — 데이터, 셋업 5종, 운용 계획, 리스크 5기준, AI 부서, 결재 카드
- [x] 백테스트: 셋업 규칙을 과거 3년에 돌려 승률·손익비·최대낙폭 표시 (20회 미만이면 '신뢰 부족' 표시)
- [x] 자가학습 채점: 지난 계획이 목표/손절 어디에 닿았는지 (`python -m aisec.review`)
- [ ] 예약 실행: 평일 07:30 브리핑
- [x] 모의투자 장부: 승인한 종목을 가상 매수해 성적표 기록 (`python -m aisec.paper`)
- [ ] 증권사 API: 모의계좌 먼저. 매수는 내 승인, 손절만 규칙대로
- [ ] 자가학습: 지난 결재와 실제 결과를 비교해 부서별 적중률 공개
- [x] 공시·재무 원본: DART 공시 꼬리표, 대가 점검표(그레이엄·버핏·린치), 최근 분기 실적 (2026-11-30)
- [ ] 논지 추적: 보유 종목을 산 이유(근거·위험·촉매)를 적어 두고 새 공시·사업보고서로 다시 보기

> 이 시스템은 투자 권유가 아닙니다. 과거에 잘 맞던 규칙도 앞으로는 틀릴 수 있습니다.
