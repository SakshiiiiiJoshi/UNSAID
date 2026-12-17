/**
 * Wrapped Vault Keyring Persistence (IndexedDB ONLY — never localStorage).
 * Only stores PBKDF2+AES-GCM encrypted keyring blobs; plaintext keys stay in React memory.
 */

const DB_NAME = "unsaid_vault_keystore";
const STORE_NAME = "keyrings";
const DB_VERSION = 1;

function openKeystoreDb() {
  if (typeof window === "undefined" || !window.indexedDB) {
    return Promise.resolve(null);
  }
  return new Promise((resolve, reject) => {
    const request = window.indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "userId" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function loadWrappedVaultBundle(userId) {
  if (!userId) return null;
  const db = await openKeystoreDb();
  if (!db) return null;
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const req = tx.objectStore(STORE_NAME).get(userId);
    req.onsuccess = () => resolve(req.result || null);
    req.onerror = () => reject(req.error);
  });
}

export async function saveWrappedVaultBundle(bundle) {
  if (!bundle?.userId) return;
  const db = await openKeystoreDb();
  if (!db) return;
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const req = tx.objectStore(STORE_NAME).put(bundle);
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error);
  });
}

export async function deleteWrappedVaultBundle(userId) {
  if (!userId) return;
  const db = await openKeystoreDb();
  if (!db) return;
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const req = tx.objectStore(STORE_NAME).delete(userId);
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error);
  });
}
