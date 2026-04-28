# 📈 MarketPulse — NSE Stock Intelligence Dashboard

A mini financial data platform built for the **Jarnox Internship Assignment**.  
Real NSE data · FastAPI · SQLite · Interactive Dashboard.

---

## 🚀 Quick Start

```bash
# 1. Clone & enter project
git clone <repo-url>
cd stock-dashboard

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
uvicorn backend.main:app --reload --port 8000

# 4. Open in browser
#    Dashboard  → http://localhost:8000/dashboard
#    Swagger UI → http://localhost:8000/docs
```

---

## 🧩 Project Structure

```
stock-dashboard/
├── backend/
│   └── main.py          # FastAPI app — all routes + data logic
├── frontend/
│   └── index.html       # Single-page dashboard (Chart.js)
├── data/
│   └── stocks.db        # SQLite cache (auto-created on first run)
├── requirements.txt
└── README.md
```

---

## 📡 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/companies` | GET | List all 10 tracked NSE companies |
| `/data/{symbol}?days=30` | GET | OHLCV + metrics for last N days |
| `/summary/{symbol}` | GET | 52-week high/low, avg, volatility score |
| `/compare?symbol1=INFY&symbol2=TCS&days=90` | GET | Normalized comparison + correlation |
| `/gainers-losers` | GET | Top 3 gainers, losers + sentiment index |

**Swagger docs:** `http://localhost:8000/docs`

---

## 🔢 Calculated Metrics

### Standard
| Metric | Formula |
|---|---|
| Daily Return % | `(Close - Open) / Open × 100` |
| 7-Day Moving Average | Rolling mean of Close over 7 sessions |
| 20-Day Moving Average | Rolling mean of Close over 20 sessions |
| 52-Week High / Low | Max / Min of `high` / `low` over 365 days |

### Custom Metrics (Creativity)

**Volatility Score (0–100)**  
Measures how wildly a stock moves. Calculated from the 30-day standard deviation of daily returns, normalized to a 0–100 scale (where 100 = ±4% average daily swing).  
> `score = min(100, std_dev_30d / 4.0 × 100)`

**Correlation Coefficient**  
Pearson correlation between two stocks' daily returns. Values close to +1 mean they move together; values near -1 mean they move inversely.

**Market Sentiment Index (0–100)**  
A composite mood indicator. Computed as `50 + mean_daily_return × 10`, clipped to [0, 100]. Above 60 = Bullish, Below 40 = Bearish, else Neutral.

---

## 📊 Dashboard Features

- **Company sidebar** with live daily return badges
- **Price chart** with 30D / 90D / 180D / 1Y filters
- **7-day MA overlay** on price chart
- **Top Gainers & Losers** panel
- **Market Sentiment Index** with animated indicator bar
- **Stock Comparison** — normalized performance (base 100) + correlation badge
- **Stat cards** — price, 52-week high/low, avg close, volatility score

---

## 🏗️ Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Backend | FastAPI + Uvicorn |
| Data Source | yfinance (Yahoo Finance) |
| Database | SQLite (via stdlib `sqlite3`) |
| Data Processing | Pandas, NumPy |
| Frontend | Vanilla JS + Chart.js 4 |
| Fonts | Syne + Space Mono (Google Fonts) |

---

## ⚡ Design Decisions

1. **SQLite caching** — First request fetches 1 year from yfinance; subsequent requests serve from local DB. This makes the API fast after warmup and avoids rate limits.

2. **Single-file frontend** — No build step needed. The entire dashboard is `frontend/index.html`, served directly by FastAPI's `StaticFiles`.

3. **Custom volatility score** — Rather than raw std-dev (hard to interpret), I normalize it to 0–100 for clarity. Color-coded: green = calm, yellow = moderate, red = volatile.

4. **Sentiment Index** — A simple but memorable mock index that makes the dashboard feel alive even without real sentiment data.

---

## 🌐 Deployment (Optional)

**Render (free tier):**
1. Push to GitHub
2. New Web Service → connect repo → Build: `pip install -r requirements.txt` → Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`

**Docker:**
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 📸 Screenshots

> Run the app and visit `http://localhost:8000/dashboard` to see the dashboard.

---

*Built with curiosity and care for the Jarnox Internship 2025 🚀*
