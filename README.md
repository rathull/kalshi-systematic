# Kalshi Momentum Trading System

A simple, modular momentum trading strategy for Kalshi prediction markets.

## Strategy Overview

This system implements a **dual moving average crossover** momentum strategy:

### How It Works

1. **Calculate two moving averages** of recent prices:
   - **Short MA** (default: 5 periods) - responds quickly to price changes
   - **Long MA** (default: 20 periods) - smooths out noise, shows trend

2. **Generate trading signals**:
   - **BUY** when Short MA crosses above Long MA (bullish momentum)
   - **SELL** when Short MA crosses below Long MA (bearish momentum)

3. **Threshold filter**: Only trade when the percentage difference between MAs exceeds a threshold (default: 2%) to avoid whipsaws.

### Why Momentum Works in Prediction Markets

Prediction markets often exhibit momentum due to:
- **Information cascades**: New information causes price moves that attract more traders
- **Delayed reactions**: Not all participants react instantly to news
- **Sports/events**: During live events, prices trend as the outcome becomes clearer

## Installation

```bash
# Clone and enter the project
cd kalshi-systematic

# Install dependencies with uv
uv sync
```

## Configuration

1. Create a `.env` file with your Kalshi API key ID:
```
KALSHI_API_KEY_ID=your-api-key-id-here
```

2. Ensure your private key is saved as `kalshi_api_private_key.txt`

## Usage

### Get Market Information

```bash
uv run python main.py info --ticker SOME-MARKET-TICKER
```

### Backtesting

Run a backtest on historical data:

```bash
# Basic backtest (last 24 hours)
uv run python main.py backtest --ticker SOME-TICKER

# Custom strategy parameters
uv run python main.py backtest --ticker SOME-TICKER \
    --short-window 3 \
    --long-window 10 \
    --threshold 3.0

# Specify time range
uv run python main.py backtest --ticker SOME-TICKER \
    --start-ts 1704067200 \
    --end-ts 1704153600

# Verbose output (show each trade)
uv run python main.py backtest --ticker SOME-TICKER -v
```

#### Backtest Options

| Option | Default | Description |
|--------|---------|-------------|
| `--short-window` | 5 | Fast moving average period |
| `--long-window` | 20 | Slow moving average period |
| `--threshold` | 2.0 | Min % difference to trigger signal |
| `--lookback-hours` | 24 | Hours of history to analyze |
| `--initial-balance` | 100 | Starting balance in dollars |
| `--contracts` | 10 | Contracts per trade |
| `--verbose` | false | Print detailed trade log |

### Live Trading

```bash
# Dry run (no real orders)
uv run python main.py live --ticker SOME-TICKER

# Custom poll interval and position limits
uv run python main.py live --ticker SOME-TICKER \
    --poll-interval 10 \
    --max-position 20

# Real trading (use with caution!)
uv run python main.py live --ticker SOME-TICKER --no-dry-run
```

#### Live Trading Options

| Option | Default | Description |
|--------|---------|-------------|
| `--poll-interval` | 5.0 | Seconds between price checks |
| `--contracts` | 1 | Contracts per trade |
| `--max-position` | 10 | Maximum position size |
| `--duration` | ∞ | Max runtime in minutes |
| `--no-dry-run` | false | Execute real orders |

### API Environment

```bash
# Use demo API (default)
uv run python main.py --demo backtest --ticker SOME-TICKER

# Use production API
uv run python main.py --prod backtest --ticker SOME-TICKER
```

## Project Structure

```
kalshi-systematic/
├── main.py              # CLI entry point
├── src/
│   ├── kalshi_client.py # API client with authentication
│   ├── strategy.py      # Momentum strategy implementation
│   ├── backtest.py      # Backtesting engine
│   └── live.py          # Live trading engine
├── .env                 # API credentials (not in git)
├── kalshi_api_private_key.txt  # RSA private key (not in git)
└── pyproject.toml       # Dependencies
```

## Understanding the Output

### Backtest Results

```
=== Backtest Results ===
Total Trades:    12       # Number of round-trip trades
Winning Trades:  8        # Trades with positive P&L
Losing Trades:   4        # Trades with negative P&L
Win Rate:        66.7%    # Percentage of winning trades
Total P&L:       $5.30    # Net profit/loss
Avg Trade P&L:   $0.44    # Average profit per trade
Max Drawdown:    $2.10    # Largest peak-to-trough decline
Sharpe Ratio:    0.85     # Risk-adjusted returns
========================
```

## Strategy Parameters Guide

### Aggressive (More Trades)
```bash
--short-window 3 --long-window 8 --threshold 1.0
```

### Conservative (Fewer, Higher-Confidence Trades)
```bash
--short-window 10 --long-window 30 --threshold 5.0
```

### For Fast-Moving Events (Sports)
```bash
--short-window 3 --long-window 10 --threshold 2.0 --poll-interval 2
```

## Disclaimer

This is for educational purposes only. Trading prediction markets involves risk.
Always test thoroughly with the demo API before using real funds.
