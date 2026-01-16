"""
1. Calculate the short-term moving average of recent prices
2. Calculate the longer-term moving average
3. When short MA crosses above long MA -> BUY (bullish momentum)
4. When short MA crosses below long MA -> SELL (bearish momentum)
"""

from dataclasses import dataclass, field
from typing import Optional
from collections import deque


@dataclass
class Signal:
    """Trading signal produced by the strategy."""
    action: Optional[str]  # 'buy', 'sell', or None (hold)
    side: str = "yes"      # Always trade 'yes' side for simplicity
    confidence: float = 0.0
    reason: str = ""


@dataclass
class MomentumStrategy:
    """
    Generates buy signals when short MA > long MA (upward momentum)
    and sell signals when short MA < long MA (downward momentum)
    
    Attributes:
        short_window: Period for the fast moving average
        long_window: Period for the slow moving average  
        threshold: Minimum % difference to trigger a signal
    """
    short_window: int = 5
    long_window: int = 20
    threshold: float = 2.0  # Minimum % difference between MAs to trigger
    
    prices: deque = field(default_factory=lambda: deque(maxlen=100))
    position: int = 0  # Current position: +1 long, 0 flat, -1 short
    
    def __post_init__(self):
        self.prices = deque(maxlen=max(self.long_window * 2, 100))
    
    def reset(self):
        """Reset strategy state."""
        self.prices.clear()
        self.position = 0
    
    def _calculate_ma(self, window: int) -> Optional[float]:
        """Calculate simple moving average over the last N prices."""
        if len(self.prices) < window:
            return None
        recent = list(self.prices)[-window:]
        return sum(recent) / len(recent)
    
    def update(self, price: float) -> Signal:
        """
        Update strategy with new price and generate signal
        
        Args:
            price: Latest price (in cents, 0-100)
        
        Returns:
            Signal indicating action to take (buy, sell, or hold)
        """
        self.prices.append(price)
        
        # Not enough data for both MAs
        if len(self.prices) < self.long_window:
            return Signal(
                action=None,
                reason=f"Warming up: {len(self.prices)}/{self.long_window} prices"
            )
        
        short_ma = self._calculate_ma(self.short_window)
        long_ma = self._calculate_ma(self.long_window)
        
        if short_ma is None or long_ma is None:
            return Signal(action=None, reason="Insufficient data")
        
        # Calculate momentum as percentage difference between short and long MA
        momentum = ((short_ma - long_ma) / long_ma) * 100
        
        # Generate signals based on momentum
        if momentum > self.threshold and self.position <= 0:
            # Bullish crossover - buy signal
            self.position = 1
            return Signal(
                action="buy",
                side="yes",
                confidence=min(abs(momentum) / 10, 1.0),
                reason=f"Bullish momentum: short_ma={short_ma:.1f} > long_ma={long_ma:.1f} ({momentum:+.2f}%)"
            )
        
        elif momentum < -self.threshold and self.position >= 0:
            # Bearish crossover - sell signal  
            self.position = -1
            return Signal(
                action="sell",
                side="yes",
                confidence=min(abs(momentum) / 10, 1.0),
                reason=f"Bearish momentum: short_ma={short_ma:.1f} < long_ma={long_ma:.1f} ({momentum:+.2f}%)"
            )
        
        # No signal - hold current position
        return Signal(
            action=None,
            reason=f"Holding: momentum={momentum:+.2f}% (threshold=±{self.threshold}%)"
        )
    
    def get_state(self) -> dict:
        """Get current strategy state for debugging."""
        return {
            "prices_count": len(self.prices),
            "position": self.position,
            "short_ma": self._calculate_ma(self.short_window),
            "long_ma": self._calculate_ma(self.long_window),
            "last_price": self.prices[-1] if self.prices else None
        }
