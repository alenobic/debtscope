#!/usr/bin/env python3
"""
DebtScope — Live Data Fetcher
Zieht aktuelle Wirtschaftsdaten von freien APIs und schreibt sie in data.json.
Wird von Electron als Child-Process gestartet.

APIs:
- World Bank API v2: BIP, BIP/Kopf, Wachstum, Schulden, Inflation, Arbeitslosigkeit, Leistungsbilanz
- Frankfurter API (ECB): Wechselkurse + 12-Monats-History
- FreeGoldAPI / Goldpricez: Goldpreis
- OilpriceAPI: Öl (WTI/Brent)
"""

import json
import sys
import os
import time
from datetime import datetime, timedelta
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from concurrent.futures import ThreadPoolExecutor, as_completed

# ─── Config ────────────────────────────────────────────────────
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data.json')
TIMEOUT = 20  # seconds per request

# All countries with ISO3 codes
COUNTRIES = {
    "Deutschland":"DEU","Österreich":"AUT","Schweiz":"CHE","Frankreich":"FRA",
    "Großbritannien":"GBR","Italien":"ITA","Spanien":"ESP","Niederlande":"NLD",
    "Belgien":"BEL","Schweden":"SWE","Polen":"POL","Norwegen":"NOR",
    "Dänemark":"DNK","Finnland":"FIN","Irland":"IRL","Portugal":"PRT",
    "Griechenland":"GRC","Tschechien":"CZE","Ungarn":"HUN","Rumänien":"ROU",
    "Ukraine":"UKR","Türkei":"TUR","Russland":"RUS",
    "USA":"USA","Kanada":"CAN","Mexiko":"MEX",
    "Brasilien":"BRA","Argentinien":"ARG","Kolumbien":"COL","Chile":"CHL",
    "Peru":"PER","Ecuador":"ECU",
    "China":"CHN","Japan":"JPN","Indien":"IND","Südkorea":"KOR",
    "Indonesien":"IDN","Singapur":"SGP","Malaysia":"MYS","Thailand":"THA",
    "Philippinen":"PHL","Vietnam":"VNM","Pakistan":"PAK","Bangladesch":"BGD",
    "Saudi-Arabien":"SAU","VAE":"ARE","Israel":"ISR","Katar":"QAT",
    "Irak":"IRQ","Iran":"IRN",
    "Ägypten":"EGY","Nigeria":"NGA","Südafrika":"ZAF","Kenia":"KEN",
    "Ghana":"GHA","Marokko":"MAR",
    "Australien":"AUS","Neuseeland":"NZL"
}

ISO_TO_NAME = {v: k for k, v in COUNTRIES.items()}

# World Bank indicators
WB_INDICATORS = {
    'gdp': 'NY.GDP.MKTP.CD',
    'gdpPC': 'NY.GDP.PCAP.CD',
    'growth': 'NY.GDP.MKTP.KD.ZG',
    'debt': 'GC.DOD.TOTL.GD.ZS',
    'inflation': 'FP.CPI.TOTL.ZG',
    'unemployment': 'SL.UEM.TOTL.ZS',
    'currentAcc': 'BN.CAB.XOKA.GD.ZS'
}

# ─── Helper ────────────────────────────────────────────────────
def fetch_json(url, timeout=TIMEOUT):
    """Fetch JSON from URL with timeout and user agent."""
    req = Request(url, headers={'User-Agent': 'DebtScope/2.0'})
    try:
        with urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except (URLError, HTTPError, json.JSONDecodeError, Exception) as e:
        log(f"  ✗ Fehler: {url[:80]}... → {e}")
        return None

def log(msg):
    """Print to stderr so Electron can capture progress."""
    print(msg, file=sys.stderr, flush=True)

# ─── World Bank API ────────────────────────────────────────────
def fetch_worldbank_indicator(key, indicator):
    """Fetch one indicator for all countries from World Bank API."""
    log(f"  ↻ Lade {key} ({indicator})...")
    url = f"https://api.worldbank.org/v2/country/all/indicator/{indicator}?format=json&per_page=500&mrnev=1&source=2"
    data = fetch_json(url)
    if not data or len(data) < 2 or not data[1]:
        log(f"  ✗ {key}: Keine Daten")
        return key, {}, 0

    results = {}
    latest_year = 0
    for entry in data[1]:
        if entry.get('value') is None:
            continue
        iso = entry.get('countryiso3code', '')
        if iso not in ISO_TO_NAME:
            continue
        name = ISO_TO_NAME[iso]
        val = float(entry['value'])
        year = int(entry.get('date', '0'))
        if year > latest_year:
            latest_year = year

        if key == 'gdp':
            results[name] = round(val / 1e9)
        elif key == 'gdpPC':
            results[name] = round(val)
        else:
            results[name] = round(val * 10) / 10

    log(f"  ✓ {key}: {len(results)} Laender (Stand: {latest_year})")
    return key, results, latest_year

def fetch_all_worldbank():
    """Fetch all World Bank indicators in parallel."""
    log("━━━ World Bank API ━━━")
    all_data = {}
    dates = {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(fetch_worldbank_indicator, key, ind): key
            for key, ind in WB_INDICATORS.items()
        }
        for future in as_completed(futures):
            key, results, year = future.result()
            if results:
                all_data[key] = results
                if year:
                    dates[key] = f"31.12.{year}"

    return all_data, dates

# ─── Exchange Rates (Frankfurter API) ─────────────────────────
def fetch_exchange_rates():
    """Fetch current exchange rates from Frankfurter API."""
    log("━━━ Wechselkurse (Frankfurter/ECB) ━━━")
    data = fetch_json("https://api.frankfurter.dev/v1/latest?from=USD")
    if data and 'rates' in data:
        rates = data['rates']
        rates['USD'] = 1.0
        log(f"  ✓ {len(rates)} Waehrungen geladen (Stand: {data.get('date','')})")
        return rates, data.get('date', '')
    log("  ✗ Wechselkurse fehlgeschlagen")
    return {}, ''

# ─── Currency History (12 months) ─────────────────────────────
def fetch_currency_history(currency):
    """Fetch 12 month history for one currency vs USD."""
    end = datetime.now().strftime('%Y-%m-%d')
    start = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
    url = f"https://api.frankfurter.dev/v1/{start}..{end}?from=USD&to={currency}"
    data = fetch_json(url, timeout=15)
    if data and 'rates' in data:
        points = []
        for date, rates in sorted(data['rates'].items()):
            if currency in rates:
                points.append({'date': date, 'rate': rates[currency]})
        return points
    return []

def fetch_all_currency_histories():
    """Fetch currency history for all unique currencies."""
    log("━━━ Waehrungshistorie (12 Monate) ━━━")

    # Collect unique currencies (skip USD)
    currencies_used = set()
    # We'll load existing data to know which currencies we need
    try:
        with open(DATA_FILE, 'r') as f:
            existing = json.load(f)
            for name, info in existing.get('countries', {}).items():
                c = info.get('currency', '')
                if c and c != 'USD':
                    currencies_used.add(c)
    except:
        # Fallback: common currencies
        currencies_used = {'EUR','GBP','JPY','CHF','CAD','AUD','SEK','NOK','DKK',
                          'PLN','CZK','HUF','TRY','RUB','CNY','INR','KRW','BRL',
                          'MXN','ZAR','SGD','NZD','THB','MYR','IDR','PHP'}

    histories = {}
    # Only fetch currencies that Frankfurter supports (ECB reference currencies)
    supported = {'EUR','GBP','JPY','CHF','CAD','AUD','SEK','NOK','DKK','PLN','CZK',
                 'HUF','TRY','CNY','INR','KRW','BRL','MXN','ZAR','SGD','NZD','THB',
                 'MYR','IDR','PHP','RON','BGN','ISK','HRK','RUB','ILS','HKD','NZD'}

    to_fetch = currencies_used & supported
    log(f"  Lade {len(to_fetch)} Waehrungen...")

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_currency_history, c): c for c in to_fetch}
        for future in as_completed(futures):
            c = futures[future]
            try:
                points = future.result()
                if points:
                    histories[c] = points
                    log(f"  ✓ USD/{c}: {len(points)} Datenpunkte")
            except Exception as e:
                log(f"  ✗ USD/{c}: {e}")

    return histories

# ─── Commodity Prices ─────────────────────────────────────────
def fetch_commodities():
    """Fetch gold and oil prices from free APIs."""
    log("━━━ Rohstoffpreise ━━━")
    result = {'gold': 0, 'oilWTI': 0, 'oilBrent': 0}

    # Gold via free API
    gold_data = fetch_json("https://api.goldpricez.com/v1/markets/Gold/USD", timeout=10)
    if gold_data and isinstance(gold_data, dict):
        price = gold_data.get('price') or gold_data.get('close_price')
        if price:
            result['gold'] = round(float(price))
            log(f"  ✓ Gold: {result['gold']} $")

    # Fallback: try another gold endpoint
    if not result['gold']:
        try:
            gdata = fetch_json("https://data-asg.goldprice.org/dbXRates/USD", timeout=8)
            if gdata and 'items' in gdata:
                for item in gdata['items']:
                    if item.get('curr') == 'USD':
                        result['gold'] = round(item.get('xauPrice', 0))
                        log(f"  ✓ Gold (Fallback): {result['gold']} $")
                        break
        except:
            pass

    # Oil via free endpoint
    try:
        oil_data = fetch_json("https://www.oilpriceapi.com/api/v1/prices/latest", timeout=10)
        if oil_data and 'data' in oil_data:
            result['oilWTI'] = round(float(oil_data['data'].get('price', 0)), 2)
            log(f"  ✓ WTI: {result['oilWTI']} $")
    except:
        pass

    # Hardcoded fallbacks if APIs fail (updated 16.03.2026)
    if not result['gold']:
        result['gold'] = 5020
        log("  ⚠ Gold: Verwende Fallback (5020 $)")
    if not result['oilWTI']:
        result['oilWTI'] = 101
        log("  ⚠ WTI: Verwende Fallback (101 $)")
    if not result['oilBrent']:
        result['oilBrent'] = round(result['oilWTI'] * 1.04)  # Brent ~4% over WTI
        log(f"  ⚠ Brent: Geschaetzt ({result['oilBrent']} $)")

    return result

# ─── Main ─────────────────────────────────────────────────────
def main():
    start_time = time.time()
    log("╔══════════════════════════════════════╗")
    log("║   DebtScope — Daten-Aktualisierung   ║")
    log("╚══════════════════════════════════════╝")
    log("")

    # Load existing data as base (so we don't lose static fields)
    existing = {}
    try:
        with open(DATA_FILE, 'r') as f:
            existing = json.load(f)
    except:
        log("Keine bestehende data.json gefunden — erstelle neu.")

    # Fetch all data sources
    wb_data, wb_dates = fetch_all_worldbank()
    log("")
    exchange_rates, rate_date = fetch_exchange_rates()
    log("")
    commodities = fetch_commodities()
    log("")
    currency_histories = fetch_all_currency_histories()

    # Build output structure
    countries = existing.get('countries', {})

    # Merge World Bank data into countries
    for key, values in wb_data.items():
        for name, val in values.items():
            if name not in countries:
                countries[name] = {}
            countries[name][key] = val

    # Build final JSON
    now = datetime.now()
    output = {
        'lastUpdate': now.strftime('%d.%m.%Y %H:%M'),
        'lastUpdateISO': now.isoformat(),
        'dataDates': wb_dates,
        'exchangeRates': exchange_rates,
        'exchangeRateDate': rate_date,
        'commodities': {
            'gold': commodities['gold'],
            'oilWTI': commodities['oilWTI'],
            'oilBrent': commodities['oilBrent'],
            'lastUpdate': now.strftime('%d.%m.%Y %H:%M')
        },
        'currencyHistories': currency_histories,
        'countries': countries
    }

    # Write to data.json
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    elapsed = round(time.time() - start_time, 1)
    log("")
    log(f"━━━ Fertig in {elapsed}s ━━━")
    log(f"  Datei: {DATA_FILE}")
    log(f"  Weltbank: {len(wb_data)} Indikatoren")
    log(f"  Waehrungen: {len(exchange_rates)} Kurse, {len(currency_histories)} Historien")
    log(f"  Rohstoffe: Gold {commodities['gold']} $, WTI {commodities['oilWTI']} $, Brent {commodities['oilBrent']} $")

    # Print success message to stdout (Electron reads this)
    print(json.dumps({
        'success': True,
        'file': DATA_FILE,
        'indicators': len(wb_data),
        'currencies': len(exchange_rates),
        'elapsed': elapsed
    }))

if __name__ == '__main__':
    main()
