# Länder-Finanzdashboard — Mac App

Eine native Mac-App mit Electron: Schuldenquote, BIP & Wirtschaftsdaten für 45 Länder.

---

## Voraussetzung

Du brauchst **Node.js** auf deinem Mac.  
Falls noch nicht installiert → https://nodejs.org (LTS-Version herunterladen & installieren).

Prüfen ob Node installiert ist:
```bash
node --version
```

---

## Installation (3 Schritte)

### 1. Entpacken & Terminal öffnen

Entpacke die ZIP-Datei und öffne Terminal.app. Navigiere in den Ordner:

```bash
cd ~/Downloads/Laender_Finanzdashboard_App
```

(Pfad anpassen falls du es woanders entpackt hast)

### 2. Abhängigkeiten installieren

```bash
npm install
```

Das dauert 1–2 Minuten und installiert Electron.

### 3. App starten

```bash
npm start
```

Die App öffnet sich als eigenständiges Fenster — fertig!

---

## Optional: Als .app bauen (Dock-Icon)

Wenn du eine richtige .app-Datei willst, die du ins Dock ziehen kannst:

```bash
npm run build-dir
```

Die fertige App findest du dann unter:
```
dist/mac-arm64/Länder-Finanzdashboard.app
```
(oder `dist/mac/` auf Intel-Macs)

Diese .app kannst du in den Applications-Ordner kopieren.

---

## Daten

Die App enthält IWF/Weltbank-Schätzungen für 2024 (45 Länder).  
Die Daten sind in der HTML-Datei eingebettet — kein Internet nötig.
