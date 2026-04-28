"""
Stock Data Intelligence Dashboard — Backend API
Author: Internship Assignment Submission
Tech: FastAPI + yfinance + Pandas + SQLite
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import yfinance as yf
import pandas as pd
import numpy as np
import sqlite3
import os
import json
from datetime import datetime, timedelta
from typing import Optional
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
#  App Setup
# ─────────────────────────────────────────────
app = FastAPI(
    title="Stock Data Intelligence Dashboard",
    description="A mini financial data platform for NSE stocks with insights, trends, and comparisons.",
    version="1.0.0",
    contact={"name": "Jarnox Internship Assignment"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
#  Companies (NSE Blue Chips)
# ─────────────────────────────────────────────
COMPANIES = {
    "RELIANCE": {"name": "Reliance Industries", "sector": "Energy"},
    "TCS":      {"name": "Tata Consultancy Services", "sector": "IT"},
    "INFY":     {"name": "Infosys", "sector": "IT"},
    "HDFCBANK": {"name": "HDFC Bank", "sector": "Banking"},
    "ICICIBANK":{"name": "ICICI Bank", "sector": "Banking"},
    "WIPRO":    {"name": "Wipro", "sector": "IT"},
    "SBIN":     {"name": "State Bank of India", "sector": "Banking"},
    "TATAMOTORS":{"name": "Tata Motors", "sector": "Auto"},
    "BAJFINANCE":{"name": "Bajaj Finance", "sector": "Finance"},
    "HINDUNILVR":{"name": "Hindustan Unilever", "sector": "FMCG"},
}

NSE_SUFFIX = ".NS"

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "stocks.db")

# ─────────────────────────────────────────────
#  Database Setup
# ─────────────────────────────────────────────
def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_cache (
            symbol TEXT,
            date TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume INTEGER,
            daily_return REAL,
            ma7 REAL,
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ─────────────────────────────────────────────
#  Data Fetching & Processing
# ─────────────────────────────────────────────
def generate_mock_data(symbol: str, days: int = 365) -> pd.DataFrame:
    """
    Generate realistic mock OHLCV data using geometric Brownian motion.
    Used as fallback when yfinance is unavailable (e.g., offline/CI environments).
    """
    np.random.seed(sum(ord(c) for c in symbol))  # reproducible per symbol

    # Realistic base prices for NSE stocks
    BASE_PRICES = {
        "RELIANCE": 2900, "TCS": 3800, "INFY": 1650, "HDFCBANK": 1700,
        "ICICIBANK": 1100, "WIPRO": 480, "SBIN": 780, "TATAMOTORS": 950,
        "BAJFINANCE": 6900, "HINDUNILVR": 2400,
    }
    S0 = BASE_PRICES.get(symbol, 1000)
    mu = 0.0004      # daily drift (~10% annual)
    sigma = 0.015    # daily volatility

    end = datetime.now()
    dates = pd.bdate_range(end=end, periods=days)

    dt = 1
    returns = np.random.normal(mu * dt, sigma * np.sqrt(dt), len(dates))
    prices = S0 * np.cumprod(1 + returns)

    opens  = prices * np.random.uniform(0.995, 1.005, len(dates))
    highs  = prices * np.random.uniform(1.005, 1.020, len(dates))
    lows   = prices * np.random.uniform(0.980, 0.995, len(dates))
    vols   = np.random.randint(500_000, 5_000_000, len(dates))

    df = pd.DataFrame({
        "date":   dates.strftime("%Y-%m-%d"),
        "open":   np.round(opens, 2),
        "high":   np.round(highs, 2),
        "low":    np.round(lows, 2),
        "close":  np.round(prices, 2),
        "volume": vols,
    })
    return df


def fetch_and_process(symbol: str, period: str = "1y") -> pd.DataFrame:
    """Fetch stock data from yfinance (with mock fallback), enrich with metrics, cache in SQLite."""
    df = pd.DataFrame()
    try:
        ticker = yf.Ticker(symbol + NSE_SUFFIX)
        df = ticker.history(period=period)
        if not df.empty:
            df = df.reset_index()
            df.columns = [c.lower() for c in df.columns]
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            df = df[["date", "open", "high", "low", "close", "volume"]].copy()
    except Exception:
        pass

    if df.empty:
        # Fallback: realistic simulated data
        df = generate_mock_data(symbol, days=365)

    if df.empty:
        raise HTTPException(status_code=404, detail=f"No data found for symbol: {symbol}")

    # ── Calculated Metrics ──────────────────────
    df["daily_return"] = ((df["close"] - df["open"]) / df["open"] * 100).round(4)
    df["ma7"] = df["close"].rolling(window=7, min_periods=1).mean().round(2)
    df["ma20"] = df["close"].rolling(window=20, min_periods=1).mean().round(2)
    df["volatility"] = df["close"].rolling(window=14).std().round(4)  # 14-day rolling volatility

    # Handle NaN → None for JSON serialization
    df = df.where(pd.notnull(df), None)

    # ── Cache to SQLite ──────────────────────────
    conn = get_db()
    for _, row in df.iterrows():
        conn.execute("""
            INSERT OR REPLACE INTO stock_cache
            (symbol, date, open, high, low, close, volume, daily_return, ma7)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (symbol, row["date"], row["open"], row["high"], row["low"],
              row["close"], row["volume"], row["daily_return"], row["ma7"]))
    conn.commit()
    conn.close()

    return df


def get_stock_data(symbol: str, days: int = 365) -> pd.DataFrame:
    """Return cached or freshly fetched stock data for last N days."""
    conn = get_db()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT * FROM stock_cache WHERE symbol=? AND date>=? ORDER BY date",
        (symbol, cutoff)
    ).fetchall()
    conn.close()

    if len(rows) < 5:  # stale/empty cache → refetch
        df = fetch_and_process(symbol)
    else:
        df = pd.DataFrame([dict(r) for r in rows])

    cutoff_dt = datetime.now() - timedelta(days=days)
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] >= cutoff_dt].copy()
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df


# ─────────────────────────────────────────────
#  Custom Metric: Volatility Score (0–100)
# ─────────────────────────────────────────────
def compute_volatility_score(df: pd.DataFrame) -> float:
    """
    Normalize 30-day return std-dev into a 0–100 score.
    Higher = more volatile.
    """
    recent = df.tail(30)["daily_return"].dropna()
    if recent.empty:
        return 0.0
    raw = recent.std()
    # Typical NSE daily return std: 0.5% (calm) to 4% (wild)
    score = min(100, round((raw / 4.0) * 100, 1))
    return score


# ─────────────────────────────────────────────
#  Routes
# ─────────────────────────────────────────────

@app.get("/", tags=["Root"])
def root():
    return {"message": "Stock Data Intelligence API is running 🚀", "docs": "/docs"}


@app.get("/companies", tags=["Companies"],
         summary="List all available companies")
def get_companies():
    """Returns the list of all tracked NSE companies with metadata."""
    return [
        {"symbol": sym, **meta}
        for sym, meta in COMPANIES.items()
    ]


@app.get("/data/{symbol}", tags=["Stock Data"],
         summary="Last 30 days of OHLCV + metrics")
def get_data(symbol: str, days: int = Query(default=30, ge=1, le=365)):
    """
    Returns last `days` days (default 30) of stock data including:
    - OHLCV (Open, High, Low, Close, Volume)
    - Daily Return %
    - 7-day Moving Average
    - 20-day Moving Average
    - 14-day Rolling Volatility
    """
    symbol = symbol.upper()
    if symbol not in COMPANIES:
        raise HTTPException(status_code=404, detail=f"Symbol '{symbol}' not in tracked list.")
    df = get_stock_data(symbol, days=days)
    return {
        "symbol": symbol,
        "company": COMPANIES[symbol]["name"],
        "days": days,
        "data": df.to_dict(orient="records")
    }


@app.get("/summary/{symbol}", tags=["Stock Data"],
         summary="52-week high, low, avg close + volatility score")
def get_summary(symbol: str):
    """
    Returns summary stats for a symbol:
    - 52-week High & Low
    - Average Close (52-week)
    - Current Price
    - Volatility Score (0–100, custom metric)
    - Best & Worst single-day returns
    """
    symbol = symbol.upper()
    if symbol not in COMPANIES:
        raise HTTPException(status_code=404, detail=f"Symbol '{symbol}' not found.")
    df = get_stock_data(symbol, days=365)
    if df.empty:
        raise HTTPException(status_code=404, detail="No data available.")

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["daily_return"] = pd.to_numeric(df["daily_return"], errors="coerce")

    volatility_score = compute_volatility_score(df)
    current_price = round(float(df["close"].iloc[-1]), 2)
    week52_high = round(float(df["high"].max()), 2) if "high" in df else round(float(df["close"].max()), 2)
    week52_low = round(float(df["low"].min()), 2) if "low" in df else round(float(df["close"].min()), 2)
    avg_close = round(float(df["close"].mean()), 2)
    best_day = round(float(df["daily_return"].max()), 4)
    worst_day = round(float(df["daily_return"].min()), 4)

    return {
        "symbol": symbol,
        "company": COMPANIES[symbol]["name"],
        "sector": COMPANIES[symbol]["sector"],
        "current_price": current_price,
        "week52_high": week52_high,
        "week52_low": week52_low,
        "avg_close_52w": avg_close,
        "best_day_return_pct": best_day,
        "worst_day_return_pct": worst_day,
        "volatility_score": volatility_score,
        "volatility_label": (
            "🔴 High" if volatility_score > 66 else
            "🟡 Medium" if volatility_score > 33 else
            "🟢 Low"
        ),
    }


@app.get("/compare", tags=["Analysis"],
         summary="Compare two stocks' performance")
def compare_stocks(
    symbol1: str = Query(..., example="INFY"),
    symbol2: str = Query(..., example="TCS"),
    days: int = Query(default=90, ge=7, le=365)
):
    """
    Compare two stocks over the specified period.
    Returns:
    - Normalized price performance (base 100)
    - Correlation coefficient of daily returns
    - Average return comparison
    - Volatility scores
    """
    s1, s2 = symbol1.upper(), symbol2.upper()
    for s in [s1, s2]:
        if s not in COMPANIES:
            raise HTTPException(status_code=404, detail=f"Symbol '{s}' not tracked.")

    df1 = get_stock_data(s1, days=days)[["date", "close", "daily_return"]].copy()
    df2 = get_stock_data(s2, days=days)[["date", "close", "daily_return"]].copy()

    df1 = df1.rename(columns={"close": "close1", "daily_return": "return1"})
    df2 = df2.rename(columns={"close": "close2", "daily_return": "return2"})
    merged = pd.merge(df1, df2, on="date").dropna()

    # Normalize to 100
    merged["norm1"] = (merged["close1"] / merged["close1"].iloc[0] * 100).round(2)
    merged["norm2"] = (merged["close2"] / merged["close2"].iloc[0] * 100).round(2)

    corr = round(float(merged["return1"].corr(merged["return2"])), 4)
    avg_return1 = round(float(merged["return1"].mean()), 4)
    avg_return2 = round(float(merged["return2"].mean()), 4)

    return {
        "symbol1": s1,
        "symbol2": s2,
        "company1": COMPANIES[s1]["name"],
        "company2": COMPANIES[s2]["name"],
        "days": days,
        "correlation": corr,
        "correlation_label": (
            "Strong Positive" if corr > 0.7 else
            "Moderate Positive" if corr > 0.3 else
            "Weak/No Correlation" if corr > -0.3 else
            "Negative Correlation"
        ),
        "avg_daily_return_pct": {s1: avg_return1, s2: avg_return2},
        "volatility_score": {
            s1: compute_volatility_score(get_stock_data(s1, days=days)),
            s2: compute_volatility_score(get_stock_data(s2, days=days)),
        },
        "normalized_performance": merged[["date", "norm1", "norm2"]].to_dict(orient="records"),
    }


@app.get("/gainers-losers", tags=["Analysis"],
         summary="Top gainers and losers today")
def top_gainers_losers():
    """
    Returns top 3 gainers and losers based on the latest daily return.
    Also includes a mock sentiment index.
    """
    results = []
    for sym in COMPANIES:
        try:
            df = get_stock_data(sym, days=5)
            if not df.empty:
                last = df.iloc[-1]
                results.append({
                    "symbol": sym,
                    "company": COMPANIES[sym]["name"],
                    "close": round(float(last["close"]), 2),
                    "daily_return_pct": round(float(last["daily_return"]), 4),
                })
        except Exception:
            continue

    results.sort(key=lambda x: x["daily_return_pct"], reverse=True)
    gainers = results[:3]
    losers = results[-3:][::-1]

    # Mock Sentiment Index: weighted avg of all daily returns mapped to 0–100
    returns = [r["daily_return_pct"] for r in results]
    avg_ret = np.mean(returns) if returns else 0
    sentiment = round(min(100, max(0, 50 + avg_ret * 10)), 1)

    return {
        "top_gainers": gainers,
        "top_losers": losers,
        "market_sentiment_index": sentiment,
        "sentiment_label": (
            "Bullish 🟢" if sentiment > 60 else
            "Bearish 🔴" if sentiment < 40 else
            "Neutral 🟡"
        ),
    }


# ─────────────────────────────────────────────
#  Serve Frontend
# ─────────────────────────────────────────────
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/dashboard", include_in_schema=False)
    def dashboard():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
