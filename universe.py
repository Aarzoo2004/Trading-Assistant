"""
The scanning universe: every ticker the Scanner looks across when finding
top gainers/losers/unusual volume/breakouts. This is deliberately a curated
set of liquid, well-known names rather than the literal entire global market
(that needs a paid institutional data feed) — but it's broad enough to find
real opportunities across sectors, not just your watchlist.

Edit freely: add or remove tickers in any section.
"""

STOCK_UNIVERSE = [
    # Technology
    {"ticker": "AAPL", "name": "Apple Inc.", "sector": "Technology"},
    {"ticker": "MSFT", "name": "Microsoft Corp.", "sector": "Technology"},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "sector": "Technology"},
    {"ticker": "AMD", "name": "Advanced Micro Devices", "sector": "Technology"},
    {"ticker": "AVGO", "name": "Broadcom Inc.", "sector": "Technology"},
    {"ticker": "ORCL", "name": "Oracle Corp.", "sector": "Technology"},
    {"ticker": "CRM", "name": "Salesforce Inc.", "sector": "Technology"},
    {"ticker": "ADBE", "name": "Adobe Inc.", "sector": "Technology"},
    {"ticker": "INTC", "name": "Intel Corp.", "sector": "Technology"},
    {"ticker": "CSCO", "name": "Cisco Systems", "sector": "Technology"},
    {"ticker": "IBM", "name": "IBM Corp.", "sector": "Technology"},
    {"ticker": "QCOM", "name": "Qualcomm Inc.", "sector": "Technology"},
    # Communication Services
    {"ticker": "GOOGL", "name": "Alphabet Inc.", "sector": "Communication Services"},
    {"ticker": "META", "name": "Meta Platforms Inc.", "sector": "Communication Services"},
    {"ticker": "NFLX", "name": "Netflix Inc.", "sector": "Communication Services"},
    {"ticker": "DIS", "name": "Walt Disney Co.", "sector": "Communication Services"},
    {"ticker": "TMUS", "name": "T-Mobile US", "sector": "Communication Services"},
    # Consumer Discretionary
    {"ticker": "AMZN", "name": "Amazon.com Inc.", "sector": "Consumer Discretionary"},
    {"ticker": "TSLA", "name": "Tesla Inc.", "sector": "Consumer Discretionary"},
    {"ticker": "HD", "name": "Home Depot", "sector": "Consumer Discretionary"},
    {"ticker": "NKE", "name": "Nike Inc.", "sector": "Consumer Discretionary"},
    {"ticker": "MCD", "name": "McDonald's Corp.", "sector": "Consumer Discretionary"},
    {"ticker": "SBUX", "name": "Starbucks Corp.", "sector": "Consumer Discretionary"},
    # Consumer Staples
    {"ticker": "WMT", "name": "Walmart Inc.", "sector": "Consumer Staples"},
    {"ticker": "PG", "name": "Procter & Gamble", "sector": "Consumer Staples"},
    {"ticker": "KO", "name": "Coca-Cola Co.", "sector": "Consumer Staples"},
    {"ticker": "PEP", "name": "PepsiCo Inc.", "sector": "Consumer Staples"},
    {"ticker": "COST", "name": "Costco Wholesale", "sector": "Consumer Staples"},
    # Financials
    {"ticker": "JPM", "name": "JPMorgan Chase", "sector": "Financials"},
    {"ticker": "BAC", "name": "Bank of America", "sector": "Financials"},
    {"ticker": "WFC", "name": "Wells Fargo", "sector": "Financials"},
    {"ticker": "GS", "name": "Goldman Sachs", "sector": "Financials"},
    {"ticker": "V", "name": "Visa Inc.", "sector": "Financials"},
    {"ticker": "MA", "name": "Mastercard Inc.", "sector": "Financials"},
    {"ticker": "AXP", "name": "American Express", "sector": "Financials"},
    # Healthcare
    {"ticker": "LLY", "name": "Eli Lilly & Co.", "sector": "Healthcare"},
    {"ticker": "UNH", "name": "UnitedHealth Group", "sector": "Healthcare"},
    {"ticker": "JNJ", "name": "Johnson & Johnson", "sector": "Healthcare"},
    {"ticker": "PFE", "name": "Pfizer Inc.", "sector": "Healthcare"},
    {"ticker": "ABBV", "name": "AbbVie Inc.", "sector": "Healthcare"},
    {"ticker": "MRK", "name": "Merck & Co.", "sector": "Healthcare"},
    # Industrials
    {"ticker": "BA", "name": "Boeing Co.", "sector": "Industrials"},
    {"ticker": "CAT", "name": "Caterpillar Inc.", "sector": "Industrials"},
    {"ticker": "GE", "name": "General Electric", "sector": "Industrials"},
    {"ticker": "UPS", "name": "United Parcel Service", "sector": "Industrials"},
    {"ticker": "HON", "name": "Honeywell Intl.", "sector": "Industrials"},
    # Energy
    {"ticker": "XOM", "name": "Exxon Mobil Corp.", "sector": "Energy"},
    {"ticker": "CVX", "name": "Chevron Corp.", "sector": "Energy"},
    {"ticker": "COP", "name": "ConocoPhillips", "sector": "Energy"},
    # Materials
    {"ticker": "LIN", "name": "Linde plc", "sector": "Materials"},
    {"ticker": "FCX", "name": "Freeport-McMoRan", "sector": "Materials"},
    # Utilities
    {"ticker": "NEE", "name": "NextEra Energy", "sector": "Utilities"},
    {"ticker": "DUK", "name": "Duke Energy", "sector": "Utilities"},
    # Real Estate
    {"ticker": "PLD", "name": "Prologis Inc.", "sector": "Real Estate"},
    {"ticker": "AMT", "name": "American Tower", "sector": "Real Estate"},
    # High-beta / momentum names worth scanning
    {"ticker": "PLTR", "name": "Palantir Technologies", "sector": "Technology"},
    {"ticker": "COIN", "name": "Coinbase Global", "sector": "Financials"},
    {"ticker": "SNOW", "name": "Snowflake Inc.", "sector": "Technology"},
    {"ticker": "SHOP", "name": "Shopify Inc.", "sector": "Technology"},
    {"ticker": "UBER", "name": "Uber Technologies", "sector": "Industrials"},
    {"ticker": "ABNB", "name": "Airbnb Inc.", "sector": "Consumer Discretionary"},
    {"ticker": "MRNA", "name": "Moderna Inc.", "sector": "Healthcare"},
    {"ticker": "SMCI", "name": "Super Micro Computer", "sector": "Technology"},
    {"ticker": "ARM", "name": "Arm Holdings", "sector": "Technology"},
    {"ticker": "MU", "name": "Micron Technology", "sector": "Technology"},
]

# Sector ETFs, used to compute a real, data-driven "sector strength" ranking
# (same scoring engine, applied to the ETF itself) instead of guessing.
SECTOR_ETFS = [
    {"ticker": "XLK", "name": "Technology Select Sector SPDR", "sector": "Technology"},
    {"ticker": "XLC", "name": "Communication Services Select Sector SPDR", "sector": "Communication Services"},
    {"ticker": "XLY", "name": "Consumer Discretionary Select Sector SPDR", "sector": "Consumer Discretionary"},
    {"ticker": "XLP", "name": "Consumer Staples Select Sector SPDR", "sector": "Consumer Staples"},
    {"ticker": "XLF", "name": "Financial Select Sector SPDR", "sector": "Financials"},
    {"ticker": "XLV", "name": "Health Care Select Sector SPDR", "sector": "Healthcare"},
    {"ticker": "XLI", "name": "Industrial Select Sector SPDR", "sector": "Industrials"},
    {"ticker": "XLE", "name": "Energy Select Sector SPDR", "sector": "Energy"},
    {"ticker": "XLB", "name": "Materials Select Sector SPDR", "sector": "Materials"},
    {"ticker": "XLU", "name": "Utilities Select Sector SPDR", "sector": "Utilities"},
    {"ticker": "XLRE", "name": "Real Estate Select Sector SPDR", "sector": "Real Estate"},
]

CRYPTO_UNIVERSE = [
    {"ticker": "BTC-USD", "name": "Bitcoin", "sector": "Crypto"},
    {"ticker": "ETH-USD", "name": "Ethereum", "sector": "Crypto"},
    {"ticker": "SOL-USD", "name": "Solana", "sector": "Crypto"},
    {"ticker": "BNB-USD", "name": "BNB", "sector": "Crypto"},
    {"ticker": "XRP-USD", "name": "XRP", "sector": "Crypto"},
    {"ticker": "ADA-USD", "name": "Cardano", "sector": "Crypto"},
    {"ticker": "DOGE-USD", "name": "Dogecoin", "sector": "Crypto"},
    {"ticker": "AVAX-USD", "name": "Avalanche", "sector": "Crypto"},
    {"ticker": "DOT-USD", "name": "Polkadot", "sector": "Crypto"},
    {"ticker": "LINK-USD", "name": "Chainlink", "sector": "Crypto"},
    {"ticker": "MATIC-USD", "name": "Polygon", "sector": "Crypto"},
    {"ticker": "LTC-USD", "name": "Litecoin", "sector": "Crypto"},
    {"ticker": "TRX-USD", "name": "TRON", "sector": "Crypto"},
    {"ticker": "TON-USD", "name": "Toncoin", "sector": "Crypto"},
    {"ticker": "SUI-USD", "name": "Sui", "sector": "Crypto"},
]

ALL_UNIVERSE = STOCK_UNIVERSE + CRYPTO_UNIVERSE


def asset_class_for(ticker):
    for item in CRYPTO_UNIVERSE:
        if item["ticker"] == ticker:
            return "crypto"
    return "stock"


def lookup(ticker):
    for item in ALL_UNIVERSE + SECTOR_ETFS:
        if item["ticker"] == ticker:
            return item
    return {"ticker": ticker, "name": ticker, "sector": "Unknown"}
