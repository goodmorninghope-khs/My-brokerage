# 나의 AI 증권사

- **숫자는 코드가, 해석은 AI가.** 스크리닝·셋업(`aisec/setups.py`)·강도 점수(`aisec/strength.py`: 상대강도·추세 템플릿·종합 점수)·운용 계획(`plan.py`)·리스크 5기준(`risk.py`)·백테스트(`backtest.py`)·채점(`review.py`)은 파이썬. 마켓부·분석부·뉴스공시부·반대편부는 `.claude/agents/`. 회의 진행은 `.claude/skills/morning-brief`.
- 결재 문서의 숫자 칸은 코드가 만든 초안(`data/<날짜>/brief_draft.md`, `aisec/brief.py`)에서 옵니다. AI는 `[[…]]` 칸(의견·결론)만 채우고 숫자를 손으로 옮겨 적지 않습니다. 급변 해제 구간·국면에 맞는 셋업(`market.py`)·보유 종목 경고(`holdings.py`)도 코드가 계산합니다.
- 공시·재무는 DART(`aisec/dart.py`): 공시 꼬리표(`disclosures.py`), 그레이엄·버핏·린치 대가 점검표(`masters.py`), 최근 분기 실적. 묶음은 `company.py`. 키 `DART_API_KEY`, 도메인 `opendart.fss.or.kr`. 지난 해 숫자는 `data/dart/` 에 남겨 다시 받지 않는다.
- 원칙: 자료에 없는 숫자를 만들지 않는다. 데이터가 없으면 '휴업'한다.
- 리스크관리부의 '차단'은 AI 의견으로 뒤집지 않는다.
- 셋업 판별은 그날까지의 데이터만 쓴다(미래 데이터 금지). 백테스트와 실전이 같은 함수를 쓴다.
- 매수·매도 주문 기능은 아직 없다. 추가할 때도 사람 승인 없이 주문이 나가는 경로는 만들지 않는다.
- 테스트: `python -m pytest -q`
