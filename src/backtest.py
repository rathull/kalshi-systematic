"""
Backtesting Engine

Simulates trading on historical Kalshi data to evaluate strategy performance.
"""

import statistics
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

from .strategy import MomentumStrategy, Signal
from .kalshi_client import Trade


@dataclass
class BacktestTrade:
    """Record of a simulated trade."""
    timestamp: datetime
    action: str      # 'buy' or 'sell'
    side: str        # 'yes' or 'no'
    price: int       # in cents
    contracts: int
    pnl: float = 0.0 # Realized P&L in cents


@dataclass 
class BacktestResult:
    """Summary of backtest results."""
    total_round_trips: int   # Number of complete buy -> sell cycles
    winning_trades: int
    losing_trades: int
    total_pnl: float         # Total P&L in cents
    total_pnl_dollars: float # Total P&L in dollars
    max_drawdown: float      # Maximum drawdown in cents
    sharpe_ratio: float      # Simplified Sharpe ratio
    win_rate: float          # Percentage of winning trades
    avg_trade_pnl: float     # Average P&L per trade
    orders: list[BacktestTrade] = field(default_factory=list)  # All individual orders
    
    def __str__(self) -> str:
        return f"""
=== Backtest Results ===
Round Trips:     {self.total_round_trips}
Winning:         {self.winning_trades}
Losing:          {self.losing_trades}
Win Rate:        {self.win_rate:.1f}%
Total P&L:       ${self.total_pnl_dollars:.2f}
Avg Trade P&L:   ${self.avg_trade_pnl / 100:.2f}
Max Drawdown:    ${self.max_drawdown / 100:.2f}
Sharpe Ratio:    {self.sharpe_ratio:.2f}
========================
"""


class Backtester:
    """
    Backtesting engine for momentum strategy.
    
    Simulates trading on historical trade data and calculates
    performance metrics.
    """
    
    def __init__(
        self,
        strategy: MomentumStrategy,
        initial_balance: float = 10000.0,  # in cents ($100)
        contracts_per_trade: int = 10,
        commission: float = 0.0,  # Commission per contract in cents
        side: str = "yes"  # 'yes' or 'no' - which side to trade
    ):
        """
        Initialize backtester.
        
        Args:
            strategy: The momentum strategy to test
            initial_balance: Starting balance in cents
            contracts_per_trade: Fixed contracts per trade
            commission: Commission per contract (cents)
            side: Which side to trade ('yes' or 'no')
        """
        self.strategy = strategy
        self.initial_balance = initial_balance
        self.contracts_per_trade = contracts_per_trade
        self.commission = commission
        self.side = side
    
    def run(self, trades: list[Trade]) -> BacktestResult:
        """
        Run backtest on historical trade data.
        
        Args:
            trades: List of historical trades (should be sorted by time)
        
        Returns:
            BacktestResult with performance metrics
        """
        self.strategy.reset()
        
        balance = self.initial_balance
        peak_balance = balance
        max_drawdown = 0.0
        
        position: Optional[dict] = None  # {'side': 'yes', 'price': 50, 'contracts': 10}
        executed_trades: list[BacktestTrade] = []
        pnl_history: list[float] = []
        
        for trade in trades:
            # Use yes_price or invert for no side (no_price = 100 - yes_price)
            price = trade.yes_price if self.side == "yes" else (100 - trade.yes_price)
            signal = self.strategy.update(price)
            
            if signal.action is None:
                continue
            
            # Execute trade based on signal
            if signal.action == "buy" and position is None:
                # Open long position
                cost = price * self.contracts_per_trade
                commission = self.commission * self.contracts_per_trade
                
                if balance >= cost + commission:
                    balance -= (cost + commission)
                    position = {
                        "side": self.side,
                        "price": price,
                        "contracts": self.contracts_per_trade,
                        "entry_time": trade.created_time
                    }
                    executed_trades.append(BacktestTrade(
                        timestamp=trade.created_time,
                        action="buy",
                        side=self.side,
                        price=price,
                        contracts=self.contracts_per_trade
                    ))
            
            elif signal.action == "sell" and position is not None:
                # Close long position
                revenue = price * position["contracts"]
                commission = self.commission * position["contracts"]
                pnl = revenue - (position["price"] * position["contracts"]) - commission
                
                balance += revenue - commission
                pnl_history.append(pnl)
                
                executed_trades.append(BacktestTrade(
                    timestamp=trade.created_time,
                    action="sell",
                    side=self.side,
                    price=price,
                    contracts=position["contracts"],
                    pnl=pnl
                ))
                position = None
                
                # Track drawdown
                peak_balance = max(peak_balance, balance)
                drawdown = peak_balance - balance
                max_drawdown = max(max_drawdown, drawdown)
        
        # Close any remaining position at last price
        if position is not None and trades:
            last_yes_price = trades[-1].yes_price
            final_price = last_yes_price if self.side == "yes" else (100 - last_yes_price)
            revenue = final_price * position["contracts"]
            pnl = revenue - (position["price"] * position["contracts"])
            balance += revenue
            pnl_history.append(pnl)
            
            executed_trades.append(BacktestTrade(
                timestamp=trades[-1].created_time,
                action="sell",
                side=self.side,
                price=final_price,
                contracts=position["contracts"],
                pnl=pnl
            ))
        
        # Calculate metrics
        total_pnl = balance - self.initial_balance
        winning = [p for p in pnl_history if p > 0]
        losing = [p for p in pnl_history if p <= 0]
        
        # Simplified Sharpe ratio (using trade returns)
        if len(pnl_history) > 1:
            mean_pnl = statistics.mean(pnl_history)
            std_pnl = statistics.stdev(pnl_history)
            sharpe = mean_pnl / std_pnl if std_pnl > 0 else 0
        else:
            sharpe = 0.0
        
        # Round trips = number of complete buy→sell cycles
        num_round_trips = len(pnl_history)
        
        return BacktestResult(
            total_round_trips=num_round_trips,
            winning_trades=len(winning),
            losing_trades=len(losing),
            total_pnl=total_pnl,
            total_pnl_dollars=total_pnl / 100,
            max_drawdown=max_drawdown,
            sharpe_ratio=sharpe,
            win_rate=(len(winning) / num_round_trips * 100) if num_round_trips else 0,
            avg_trade_pnl=statistics.mean(pnl_history) if pnl_history else 0,
            orders=executed_trades
        )
    
    def run_from_prices(self, prices: list[tuple[datetime, float]]) -> BacktestResult:
        """
        Run backtest on a list of (timestamp, price) tuples.
        
        Convenience method for testing without full Trade objects.
        """
        fake_trades = [
            Trade(
                trade_id=str(i),
                ticker="TEST",
                yes_price=int(price),
                count=1,
                taker_side="yes",
                created_time=ts
            )
            for i, (ts, price) in enumerate(prices)
        ]
        return self.run(fake_trades)
