"""
Your watchlist. Edit this file to change which stocks/crypto get scanned —
no other code changes needed. `ticker` must be a valid Yahoo Finance symbol
(crypto symbols use the -USD suffix, e.g. BTC-USD).
"""

WATCHLIST = [
    # -- Stocks --
    {"ticker": "AAPL", "name": "Apple Inc.", "asset_class": "stock"},
    {"ticker": "MSFT", "name": "Microsoft Corp.", "asset_class": "stock"},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "asset_class": "stock"},
    {"ticker": "AMZN", "name": "Amazon.com Inc.", "asset_class": "stock"},
    {"ticker": "TSLA", "name": "Tesla Inc.", "asset_class": "stock"},
    {"ticker": "GOOGL", "name": "Alphabet Inc.", "asset_class": "stock"},
    {"ticker": "META", "name": "Meta Platforms Inc.", "asset_class": "stock"},
    {"ticker": "AMD", "name": "Advanced Micro Devices", "asset_class": "stock"},

    # -- Crypto --
    {"ticker": "BTC-USD", "name": "Bitcoin", "asset_class": "crypto"},
    {"ticker": "ETH-USD", "name": "Ethereum", "asset_class": "crypto"},
    {"ticker": "SOL-USD", "name": "Solana", "asset_class": "crypto"},
    {"ticker": "BNB-USD", "name": "BNB", "asset_class": "crypto"},
    {"ticker": "XRP-USD", "name": "XRP", "asset_class": "crypto"},
]
