#!/usr/bin/env python3
"""Test script to verify Telegram alerting integration.

Sends a mock insider trading alert through the real TelegramChannel and
AlertFormatter to confirm that TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
are correctly configured and messages are delivered.

Usage:
    python scripts/test_telegram_alert.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from decimal import Decimal

# Allow running from the repo root without installing the package.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from polymarket_insider_tracker.alerter.channels.telegram import TelegramChannel
from polymarket_insider_tracker.alerter.formatter import AlertFormatter
from polymarket_insider_tracker.detector.models import FreshWalletSignal, RiskAssessment
from polymarket_insider_tracker.ingestor.models import TradeEvent
from polymarket_insider_tracker.profiler.models import WalletProfile


# ---------------------------------------------------------------------------
# Mock data helpers
# ---------------------------------------------------------------------------

def _make_mock_trade() -> TradeEvent:
    """Build a realistic-looking mock trade event."""
    return TradeEvent(
        market_id="0xabc123def456abc123def456abc123def456abc123def456abc123def456abc1",
        trade_id="0xdeadbeefcafe0000111122223333444455556666777788889999aaaabbbbcccc",
        wallet_address="0x9f8e7d6c5b4a3f2e1d0c9b8a7f6e5d4c3b2a1f0e",
        side="BUY",
        outcome="Yes",
        outcome_index=0,
        price=Decimal("0.073"),
        size=Decimal("68493"),  # ~$5,000 notional at $0.073
        timestamp=datetime.now(UTC),
        asset_id="71321045679252212594626385532706912750332728571942532289631379312455583992563",
        market_slug="will-the-fed-cut-rates-in-september-2025",
        event_slug="fed-rate-decision-september-2025",
        event_title="Will the Fed cut rates in September 2025?",
    )


def _make_mock_wallet_profile(wallet_address: str) -> WalletProfile:
    """Build a mock wallet profile for a suspiciously fresh wallet."""
    return WalletProfile(
        address=wallet_address,
        nonce=3,
        first_seen=datetime.now(UTC),
        age_hours=1.5,  # Only 90 minutes old
        is_fresh=True,
        total_tx_count=3,
        matic_balance=Decimal("2000000000000000000"),   # 2 MATIC
        usdc_balance=Decimal("5000000000"),              # 5,000 USDC (6 decimals)
        fresh_threshold=5,
    )


def _make_mock_fresh_wallet_signal(
    trade: TradeEvent,
    wallet_profile: WalletProfile,
) -> FreshWalletSignal:
    """Build a mock fresh wallet signal with realistic factor scores."""
    return FreshWalletSignal(
        trade_event=trade,
        wallet_profile=wallet_profile,
        confidence=0.87,
        factors={
            "base": 0.50,
            "brand_new_bonus": 0.20,
            "large_trade_bonus": 0.10,
            "age_bonus": 0.07,
        },
    )


def _make_mock_risk_assessment() -> RiskAssessment:
    """Assemble a complete high-risk assessment from mock components."""
    trade = _make_mock_trade()
    wallet_profile = _make_mock_wallet_profile(trade.wallet_address)
    fresh_signal = _make_mock_fresh_wallet_signal(trade, wallet_profile)

    return RiskAssessment(
        trade_event=trade,
        wallet_address=trade.wallet_address,
        market_id=trade.market_id,
        fresh_wallet_signal=fresh_signal,
        size_anomaly_signal=None,
        signals_triggered=1,
        weighted_score=0.87,
        should_alert=True,
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")

    if not bot_token:
        print("ERROR: TELEGRAM_BOT_TOKEN environment variable is not set.")
        sys.exit(1)

    if not chat_id:
        print("ERROR: TELEGRAM_CHAT_ID environment variable is not set.")
        sys.exit(1)

    print("Building mock insider trading alert...")
    assessment = _make_mock_risk_assessment()

    formatter = AlertFormatter(verbosity="detailed")
    formatted = formatter.format(assessment)

    print(f"\n--- Plain-text preview ---\n{formatted.plain_text}\n--------------------------\n")

    print(f"Sending alert to Telegram chat {chat_id!r} ...")
    channel = TelegramChannel(bot_token=bot_token, chat_id=chat_id)
    success = await channel.send(formatted)

    if success:
        print("✅  Alert delivered successfully.")
    else:
        print("❌  Alert delivery failed. Check the logs above for details.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
