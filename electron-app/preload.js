const { contextBridge, ipcRenderer } = require('electron');

// Track listener to avoid duplicates
let progressCallback = null;

contextBridge.exposeInMainWorld('debtscope', {
  // Trigger Python data fetch
  fetchData: () => ipcRenderer.invoke('fetch-data'),

  // Read cached data.json
  readData: () => ipcRenderer.invoke('read-data'),

  // Check if Python is available
  checkPython: () => ipcRenderer.invoke('check-python'),

  // Listen for progress updates (replaces previous listener)
  onFetchProgress: (callback) => {
    if (progressCallback) {
      ipcRenderer.removeListener('fetch-progress', progressCallback);
    }
    progressCallback = (event, message) => callback(message);
    ipcRenderer.on('fetch-progress', progressCallback);
  }
});
