# Credit Bond Trading Terminal

Single-page Streamlit credit bond dashboard inspired by the supplied Refinitiv screenshots. There are no Streamlit tabs or separate app pages: the full bond universe and ticker are on the main screen.

## Features
- 10 illustrative corporate bonds, including 2 callable and 2 puttable instruments.
- NWD MTN Ltd 3.000% 10-Mar-2028 seeded near the screenshot's displayed bid/ask and yield.
- Bid/ask prices and yields, mid yield, spread, coupon, maturity, rating, sector and currency.
- Effective duration, convexity and DV01 estimates.
- Yield-shock slider and full-repricing clean-price P&L table.
- Hover-enabled relative-value chart with coupon, yield, price, duration, convexity, DV01 and +/-25bp P&L.
- Dealer quote board, order ticket, simulated order blotter and positions.
- Credit news panel and continuously moving ticker. Attempts Google News RSS; fallback headlines are marked SIMULATION.
- Pause/resume for the synthetic quote drift.

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

Open the URL printed by Streamlit, usually http://localhost:8501.

## Deploy to Streamlit Community Cloud
1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and `README.md`.
2. Visit https://share.streamlit.io/ and connect GitHub.
3. Select the repository, branch, and `app.py` as the main file.
4. Deploy.

## Important model/data limitations
- Quotes and spreads are synthetic, not live dealer contributions or executable prices.
- NWD is seeded from the approximate levels visible in your screenshot; the synthetic quote engine moves the levels after startup.
- Public RSS headlines are not a licensed institutional news feed.
- Callable and puttable treatment is a simplified par price cap/floor proxy, not a lattice, Monte Carlo, OAS or production embedded-option model.
- Bond cash flows use a simplified regular semiannual model; no irregular coupons, accrued interest, settlement calendars, default/recovery, repo, financing, taxes or FX translation.
- P&L is clean-price mark-to-market only and excludes carry, accrued interest, FX, financing and transaction costs.
- Duration is in years. Convexity is a price-curvature measure under the model's convention. DV01 is a currency amount per 1bp for $1mm face.
- Educational use only; do not use for investment decisions or live trading.
