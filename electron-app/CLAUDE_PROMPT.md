# DebtScope — Vollständiger Projekt-Kontext für Claude

## Dein Auftrag

Du bist der leitende Entwickler der Electron-App "DebtScope". Deine Aufgabe:

1. **Lies ALLE 4 Dateien** komplett durch und verstehe die gesamte Architektur
2. **Finde und fixe ALLE Fehler** — die App muss fehlerfrei starten und funktionieren
3. **Verbessere alles** was du finden kannst (Performance, UX, Code-Qualität, fehlende Edge Cases)
4. **Teste den Code** — prüfe auf Syntax-Fehler, undefinierte Variablen, fehlende HTML-Elemente etc.

## Projektstruktur

```
electron-app/
├── main.js              ← Electron Main-Process (159 Zeilen)
├── preload.js           ← IPC-Bridge zwischen Main und Renderer (24 Zeilen)
├── fetch_data.py        ← Python-Backend: zieht Daten von APIs (325 Zeilen)
├── data.json            ← Wird von Python generiert, von Electron gelesen
├── package.json         ← Electron 28, electron-builder für macOS
├── icon.png / icon.svg  ← App-Logo
└── src/
    └── index.html       ← DIE HAUPTDATEI — Alles in einer Datei: HTML + CSS + JS (2524 Zeilen)
```

## Architektur-Übersicht

### Datenfluss
```
[User klickt ↻ Aktualisieren]
    ↓
[Electron main.js] startet Python als Child-Process
    ↓
[fetch_data.py] fragt parallel ab:
  • World Bank API v2 (7 Indikatoren: BIP, BIP/Kopf, Wachstum, Schulden, Inflation, Arbeitslosigkeit, Leistungsbilanz)
  • Frankfurter API / ECB (Wechselkurse + 12-Monats-Currency-History)
  • Gold-Preis-APIs (goldpricez, goldprice.org)
  • Öl-Preis-API (oilpriceapi.com)
    ↓
[Python schreibt data.json]
    ↓
[Electron liest data.json via IPC → preload.js → Renderer]
    ↓
[index.html] merged die JSON-Daten in die laufende App und rendert alles neu
```

### Fallback-Kette
1. Python-Backend → `data.json` (bevorzugt, wenn Electron + Python verfügbar)
2. Direkte API-Calls aus dem Browser (wenn Python fehlt — z.B. im Entwicklermodus)
3. Statische Fallback-Daten im JS-Code (wenn alles offline ist)

## Was die App kann

### Tab 1: Suche (Hauptansicht)
- Suchleiste mit ⌘K Shortcut, Auto-Suggestions, Tastatur-Navigation
- Favoriten-Leiste (localStorage)
- Nach Länderauswahl zeigt die Detailansicht:
  - **Metric Cards**: BIP nominal, BIP/Kopf, Inflation (farbcodiert), Bevölkerung
  - **Credit Ratings**: S&P und Moody's als farbige Badges im Header (AAA=grün bis CCC=rot)
  - **Gauge-Panels**: Schuldenquote, BIP-Wachstum, Inflation — jeweils mit Fortschrittsbalken + Bewertung
  - **Makro-Überblick**: 6er-Grid mit Arbeitslosenquote, Haushaltssaldo, Leistungsbilanz, Leitzins, 10J-Anleihe, Währung — inkl. Daten-Stichtage
  - **Rohstoff-Abhängigkeit**: Öl/Gas/Gold-Exposure pro Land (-3 bis +3 Skala) mit aktuellen Preisen
  - **Leitindex**: Name + Ticker des Aktienindex pro Land
  - **Währungstrend-Chart**: USD vs. Landeswährung (12 Monate), live von Frankfurter API
  - **Historischer Chart**: BIP-Wachstum letzte 10 Jahre (Chart.js)
  - **Peer-Vergleich**: BIP/Kopf Balkendiagramm vs. ähnlich große Volkswirtschaften
  - **Eckdaten**: Detaillierte Auflistung aller Kennzahlen

### Tab 2: Vergleich
- Bis zu 6 Länder nebeneinander vergleichen
- Vergleichskarten mit allen Kennzahlen
- **PDF-Export** (jsPDF + autoTable):
  - Blauer DebtScope-Header
  - Überblickstabelle (7 Spalten inkl. Inflation)
  - Vergleichende Einschätzung (auto-generierter Text)
  - Pro Land: Credit Ratings, Mini-Tabelle (6 Zeilen mit allen neuen Indikatoren), Analysetext (Schulden, Wachstum, Inflation, Historie)

### Tab 3: Ranking
- Alle 56+ Länder in sortierter Tabelle
- Filterbar nach Region
- Sortierbar nach allen Spalten (BIP, BIP/Kopf, Schulden, Wachstum, Inflation, Arbeitslosenquote)

### Sonstige Features
- **Dark/Light Mode** Toggle (⌘D)
- **Währungsumrechnung** (USD, EUR, GBP, CHF, JPY)
- **Responsive** Layout

## Datenmodell (STATIC_DATA pro Land)

Jedes Land hat diese 17 Felder:
```javascript
{
  iso: "DEU",           // ISO 3166-1 alpha-3
  gdp: 4300,            // BIP in Mrd USD
  gdpPC: 51850,         // BIP pro Kopf in USD
  debt: 58.2,           // Schuldenquote % des BIP
  growth: 0.3,          // BIP-Wachstum real %
  inflation: 1.9,       // Inflation %
  pop: 84.5,            // Bevölkerung in Mio
  currency: "EUR",      // ISO Währungscode
  region: "Europa",     // Regionsgruppe
  flag: "🇩🇪",          // Emoji-Flagge
  sp: "AAA",            // S&P Credit Rating
  moodys: "Aaa",        // Moody's Credit Rating
  unemployment: 3.4,    // Arbeitslosenquote %
  budgetBal: -1.7,      // Haushaltssaldo % BIP (negativ = Defizit)
  currentAcc: 6.2,      // Leistungsbilanz % BIP
  cbRate: 2.15,         // Leitzins Zentralbank %
  bondYield10Y: 2.45    // 10-Jahres-Staatsanleiherendite %
}
```

Zusätzliche statische Daten:
- `STOCK_INDEX[name]` → { name, ticker } pro Land
- `COMMODITY_DEP[name]` → { oil, gas, gold } Abhängigkeit (-3 bis +3)
- `DATA_DATES` → Stichtage pro Indikator
- `HISTORY[name]` → Simulierte 10-Jahres-BIP-Wachstumsdaten

## Bekannte Probleme die du fixen MUSST

1. **App startet möglicherweise nicht korrekt** — prüfe main.js, preload.js und die Init-Sequenz in index.html
2. **Python-Backend Fehler beim Aktualisieren** — prüfe fetch_data.py, IPC-Kommunikation, und Fehlerbehandlung
3. **Potentielle Race Conditions** — loadDataFromJSON() wird ggf. aufgerufen bevor data.json existiert
4. **Edge Cases bei fehlenden Daten** — manche Länder haben bondYield10Y: 0 (Iran, Irak), currency histories könnten leer sein
5. **onFetchProgress Listener** — dürfen nicht akkumulieren bei mehrfachem Klick auf Aktualisieren
6. **CSS-Fehler im Dark Mode** — manche der neuen Komponenten könnten im Dark Mode schlecht aussehen

## Wichtige Regeln

- **IMMER aktuelle Daten verwenden** — Inflationsdaten Stand Februar 2026, Leitzinsen Stand März 2026
- **Nur Länder aufnehmen die ALLE Indikatoren haben** — wenn die Weltbank-API für ein Land keinen Wert hat, Fallback auf statische Daten
- **bondYield10Y und cbRate sind NICHT über die Weltbank-API verfügbar** — diese bleiben statisch
- **Ratings (S&P, Moody's) sind statisch** — keine freie API dafür
- **Alle Texte in der App sind auf Deutsch** (aber ohne Umlaute in generierten Strings, z.B. "Ueberblick" statt "Überblick" in PDF)
- **Stand-Datum immer anzeigen** bei jedem Datenpunkt

## Technologie-Stack

- Electron 28 (macOS, electron-builder)
- Chart.js 4.4.1 (CDN)
- jsPDF 2.5.1 + jspdf-autotable 3.8.2 (CDN, für PDF-Export)
- Python 3 (fetch_data.py, gestartet als Child-Process)
- Keine weiteren npm-Abhängigkeiten außer Electron
- Alles in einer einzigen HTML-Datei (src/index.html)

## Wie du vorgehen sollst

1. Lies ALLE 4 Dateien: `src/index.html`, `main.js`, `preload.js`, `fetch_data.py`
2. Identifiziere JEDEN Fehler (Syntax, Logik, fehlende Variablen, kaputte HTML-Referenzen)
3. Fixe alles und erkläre was du geändert hast
4. Verbessere Code-Qualität, Performance, UX wo möglich
5. Stelle sicher dass `npm start` die App fehlerfrei startet
6. Stelle sicher dass der ↻ Button das Python-Backend korrekt startet und die Daten lädt
7. Stelle sicher dass ALLE Tabs (Suche, Vergleich, Ranking) korrekt funktionieren
8. Prüfe PDF-Export auf Vollständigkeit (muss alle neuen Indikatoren enthalten)
