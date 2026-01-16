"""
TODO: WIP - Live Trading Engine

Connects to Kalshi and executes trades based on momentum signals.
"""

import time
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .kalshi_client import KalshiClient
from .strategy import MomentumStrategy, Signal


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class LiveConfig:
    """Configuration for live trading."""
    ticker: str                    # Market ticker to trade
    contracts_per_trade: int = 1   # Contracts per order
    poll_interval: float = 5.0     # Seconds between price checks
    max_position: int = 10         # Maximum position size
    dry_run: bool = True           # If True, don't execute real orders


class LiveTrader:
    """
    Live trading engine for Kalshi momentum strategy.
    
    Polls the market for price updates and executes orders
    based on strategy signals.
    """
    
    def __init__(
        self,
        client: KalshiClient,
        strategy: MomentumStrategy,
        config: LiveConfig
    ):
        """
        Initialize live trader.
        
        Args:
            client: Authenticated Kalshi API client
            strategy: Momentum strategy instance
            config: Trading configuration
        """
        self.client = client
        self.strategy = strategy
        self.config = config
        self.running = False
        self.position = 0  # Current position in contracts
    
    def _get_current_price(self) -> Optional[int]:
        """Fetch current market price."""
        try:
            market = self.client.get_market(self.config.ticker)
            # Use last trade price, or mid price if available
            if market.last_price:
                return market.last_price
            if market.yes_bid and market.yes_ask:
                return (market.yes_bid + market.yes_ask) // 2
            return market.yes_bid or market.yes_ask
        except Exception as e:
            logger.error(f"Failed to get price: {e}")
            return None
    
    def _execute_signal(self, signal: Signal, price: int) -> bool:
        """
        Execute a trading signal.
        
        Returns True if order was placed successfully.
        """
        if signal.action is None:
            return False
        
        # Check position limits
        if signal.action == "buy" and self.position >= self.config.max_position:
            logger.info(f"Max position reached ({self.position}), skipping buy")
            return False
        
        if signal.action == "sell" and self.position <= 0:
            logger.info("No position to sell, skipping")
            return False
        
        contracts = min(
            self.config.contracts_per_trade,
            self.config.max_position - self.position if signal.action == "buy" 
            else self.position
        )
        
        if contracts <= 0:
            return False
        
        logger.info(
            f"Signal: {signal.action.upper()} {contracts} contracts @ {price}¢ "
            f"(confidence: {signal.confidence:.2f})"
        )
        logger.info(f"Reason: {signal.reason}")
        
        if self.config.dry_run:
            logger.info("[DRY RUN] Order not executed")
            # Update simulated position
            if signal.action == "buy":
                self.position += contracts
            else:
                self.position -= contracts
            return True
        
        try:
            order = self.client.create_order(
                ticker=self.config.ticker,
                side=signal.side,
                action=signal.action,
                count=contracts,
                order_type="market"
            )
            logger.info(f"Order placed: {order}")
            
            # Update position
            if signal.action == "buy":
                self.position += contracts
            else:
                self.position -= contracts
            
            return True
            
        except Exception as e:
            logger.error(f"Order failed: {e}")
            return False
    
    def run(self, duration: Optional[float] = None):
        """
        Start the live trading loop.
        
        Args:
            duration: Max runtime in seconds. None for infinite.
        """
        logger.info(f"Starting live trader for {self.config.ticker}")
        logger.info(f"Strategy: short_window={self.strategy.short_window}, "
                   f"long_window={self.strategy.long_window}, "
                   f"threshold={self.strategy.threshold}%")
        logger.info(f"Dry run: {self.config.dry_run}")
        
        self.running = True
        start_time = time.time()
        
        try:
            while self.running:
                # Check duration limit
                if duration and (time.time() - start_time) >= duration:
                    logger.info("Duration limit reached, stopping")
                    break
                
                # Get current price
                price = self._get_current_price()
                if price is None:
                    time.sleep(self.config.poll_interval)
                    continue
                
                # Update strategy and get signal
                signal = self.strategy.update(price)
                
                # Log state periodically
                state = self.strategy.get_state()
                logger.debug(
                    f"Price: {price}¢ | Position: {self.position} | "
                    f"Short MA: {state['short_ma']:.1f if state['short_ma'] else 'N/A'} | "
                    f"Long MA: {state['long_ma']:.1f if state['long_ma'] else 'N/A'}"
                )
                
                # Execute if we have a signal
                if signal.action:
                    self._execute_signal(signal, price)
                
                time.sleep(self.config.poll_interval)
                
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            self.running = False
            logger.info(f"Final position: {self.position} contracts")
    
    def stop(self):
        """Stop the trading loop."""
        self.running = False
