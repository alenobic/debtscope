const { app, BrowserWindow, dialog, session, nativeImage, ipcMain } = require('electron');
const path = require('path');
const { execFile, execSync } = require('child_process');
const fs = require('fs');

// Set app name for dock/taskbar
app.setName('DebtScope');

// Find Python3 binary (macOS GUI apps don't inherit shell PATH)
function findPython() {
  const candidates = [
    'python3',
    '/usr/bin/python3',
    '/usr/local/bin/python3',
    '/opt/homebrew/bin/python3',
    '/Library/Frameworks/Python.framework/Versions/Current/bin/python3',
    'python'
  ];
  for (const p of candidates) {
    try {
      execSync(`${p} --version`, { timeout: 5000, stdio: 'pipe' });
      return p;
    } catch (e) { /* try next */ }
  }
  return null;
}

let mainWindow = null;

function createWindow() {
  const iconPath = path.join(__dirname, 'icon.png');
  const appIcon = nativeImage.createFromPath(iconPath);

  mainWindow = new BrowserWindow({
    width: 960,
    height: 800,
    minWidth: 600,
    minHeight: 500,
    title: 'DebtScope',
    titleBarStyle: 'hiddenInset',
    trafficLightPosition: { x: 16, y: 16 },
    backgroundColor: '#F7F7F5',
    icon: appIcon,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    }
  });

  if (process.platform === 'darwin' && app.dock) {
    app.dock.setIcon(appIcon);
  }

  mainWindow.loadFile(path.join(__dirname, 'src', 'index.html'));

  // Handle PDF save dialog
  session.defaultSession.on('will-download', (event, item) => {
    const fileName = item.getFilename();
    if (fileName.endsWith('.pdf')) {
      const savePath = dialog.showSaveDialogSync(mainWindow, {
        title: 'PDF Report speichern',
        defaultPath: path.join(app.getPath('downloads'), fileName),
        filters: [{ name: 'PDF Dateien', extensions: ['pdf'] }]
      });
      if (savePath) {
        item.setSavePath(savePath);
      } else {
        item.cancel();
      }
    }
  });
}

// ─── IPC Handlers (register once) ───────────────────────────
function setupIPC() {
  // Run Python data fetcher
  ipcMain.handle('fetch-data', async () => {
    const pythonBin = findPython();
    if (!pythonBin) {
      return { success: false, error: 'Python3 nicht gefunden. Bitte installiere Python 3: https://python.org' };
    }

    const pythonScript = path.join(__dirname, 'fetch_data.py');
    if (!fs.existsSync(pythonScript)) {
      return { success: false, error: 'fetch_data.py nicht gefunden' };
    }

    return new Promise((resolve) => {
      console.log(`Running: ${pythonBin} ${pythonScript}`);

      const proc = execFile(pythonBin, [pythonScript], {
        timeout: 120000,
        cwd: __dirname,
        env: { ...process.env, PYTHONIOENCODING: 'utf-8' }
      }, (error, stdout, stderr) => {
        if (error) {
          console.error('Python error:', error.message);
          resolve({ success: false, error: error.message, log: stderr });
          return;
        }
        try {
          const result = JSON.parse(stdout.trim());
          resolve({ success: true, ...result, log: stderr });
        } catch (e) {
          // Python finished but no JSON output — still might have written data.json
          const dataFile = path.join(__dirname, 'data.json');
          if (fs.existsSync(dataFile)) {
            resolve({ success: true, log: stderr });
          } else {
            resolve({ success: false, error: 'Kein gültiges Ergebnis', log: stderr });
          }
        }
      });

      // Stream progress to renderer
      if (proc.stderr && mainWindow && !mainWindow.isDestroyed()) {
        proc.stderr.on('data', (data) => {
          try {
            mainWindow.webContents.send('fetch-progress', data.toString());
          } catch (e) { /* window might be closed */ }
        });
      }
    });
  });

  // Read cached data.json
  ipcMain.handle('read-data', async () => {
    const dataFile = path.join(__dirname, 'data.json');
    try {
      if (!fs.existsSync(dataFile)) {
        return { success: false, error: 'data.json existiert noch nicht' };
      }
      const content = fs.readFileSync(dataFile, 'utf-8');
      return { success: true, data: JSON.parse(content) };
    } catch (e) {
      return { success: false, error: e.message };
    }
  });

  // Check if Python is available
  ipcMain.handle('check-python', async () => {
    const pythonBin = findPython();
    return { available: !!pythonBin, path: pythonBin || '' };
  });
}

app.whenReady().then(() => {
  setupIPC();
  createWindow();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});
