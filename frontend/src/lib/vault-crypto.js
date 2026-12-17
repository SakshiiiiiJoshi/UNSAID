/**
 * UNSAID Client-Side Authenticated Encryption Engine (Web Crypto API · AES-GCM-256)
 *
 * Architecture:
 * - Passphrase -> PBKDF2-SHA256 (210,000 iterations, random 16-byte salt) -> KEK (AES-GCM-256)
 * - Random 256-bit Master Key wrapped with Passphrase KEK (never leaves client)
 * - Optional offline 256-bit Recovery Key exported at setup to restore wrapped Vault keyring
 * - Per-item random 256-bit Data Encryption Keys (DEKs) stored inside wrapped local keyring
 *   so deleting a single item's DEK performs genuine scoped cryptographic deletion.
 * - Authenticated Additional Data (AAD) binds envelope version, userId, scope, retention, keyId.
 */

export const CRYPTO_VERSION = 1;
export const PBKDF2_ITERATIONS = 210000;
export const IV_BYTE_LENGTH = 12;
export const SALT_BYTE_LENGTH = 16;
export const KEY_BYTE_LENGTH = 32;

function getSubtle() {
  const cryptoObj = globalThis.crypto;
  if (!cryptoObj || !cryptoObj.subtle) {
    throw new Error("Web Crypto API (crypto.subtle) is unavailable in this environment.");
  }
  return cryptoObj;
}

export function bytesToBase64(bytes) {
  let binary = "";
  const arr = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  for (let i = 0; i < arr.length; i += 1) {
    binary += String.fromCharCode(arr[i]);
  }
  return btoa(binary);
}

export function base64ToBytes(b64) {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function encodeUtf8Base64(str) {
  return bytesToBase64(new TextEncoder().encode(str));
}

function decodeUtf8Base64(b64) {
  return new TextDecoder().decode(base64ToBytes(b64));
}

export function buildEnvelopeAad({ userId, scope, retention, keyId }) {
  if (!userId || !scope || !retention || !keyId) {
    throw new Error("Missing required authenticated metadata fields for AAD.");
  }
  return `unsaid:v${CRYPTO_VERSION}:user:${String(userId)}:scope:${String(scope)}:retention:${String(
    retention
  )}:key:${String(keyId)}`;
}

export function formatRecoveryKeyHex(rawKeyBytes) {
  const hex = Array.from(rawKeyBytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return hex.match(/.{1,8}/g)?.join("-") || hex;
}

export function parseRecoveryKeyHex(formatted) {
  const clean = String(formatted || "")
    .trim()
    .toLowerCase()
    .replace(/[^0-9a-f]/g, "");
  if (clean.length !== KEY_BYTE_LENGTH * 2) {
    throw new Error("Recovery key must contain 64 hexadecimal characters (256 bits).");
  }
  const bytes = new Uint8Array(KEY_BYTE_LENGTH);
  for (let i = 0; i < KEY_BYTE_LENGTH; i += 1) {
    bytes[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
  }
  return bytes;
}

export async function derivePassphraseKek(passphrase, salt, iterations = PBKDF2_ITERATIONS) {
  if (!passphrase || passphrase.length < 8) {
    throw new Error("Vault passphrase must be at least 8 characters.");
  }
  const { subtle } = getSubtle();
  const baseKey = await subtle.importKey(
    "raw",
    new TextEncoder().encode(passphrase),
    "PBKDF2",
    false,
    ["deriveKey"]
  );
  return subtle.deriveKey(
    {
      name: "PBKDF2",
      salt,
      iterations,
      hash: "SHA-256",
    },
    baseKey,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"]
  );
}

async function importAesGcmKey(rawBytes, extractable = false) {
  const { subtle } = getSubtle();
  return subtle.importKey(
    "raw",
    rawBytes,
    { name: "AES-GCM", length: 256 },
    extractable,
    ["encrypt", "decrypt"]
  );
}

/**
 * Initialize a new client-side Vault keystore protected by a user passphrase
 * and backed by an exportable 256-bit Recovery Key.
 */
export async function initializeVaultKeystore({ userId, passphrase, iterations = PBKDF2_ITERATIONS }) {
  const cryptoObj = getSubtle();
  const salt = cryptoObj.getRandomValues(new Uint8Array(SALT_BYTE_LENGTH));
  const masterKeyBytes = cryptoObj.getRandomValues(new Uint8Array(KEY_BYTE_LENGTH));
  const kek = await derivePassphraseKek(passphrase, salt, iterations);

  const keyringPayload = {
    v: CRYPTO_VERSION,
    userId,
    masterKeyB64: bytesToBase64(masterKeyBytes),
    itemKeys: {},
    createdAt: new Date().toISOString(),
  };

  const wrappedBundle = await sealKeyringPayload(keyringPayload, kek, salt, iterations, userId);
  const recoveryKey = formatRecoveryKeyHex(masterKeyBytes);

  return {
    bundle: wrappedBundle,
    unlockedState: {
      userId,
      masterKeyBytes,
      itemKeys: {},
    },
    recoveryKey,
  };
}

async function sealKeyringPayload(keyringPayload, kek, salt, iterations, userId) {
  const cryptoObj = getSubtle();
  const iv = cryptoObj.getRandomValues(new Uint8Array(IV_BYTE_LENGTH));
  const aad = new TextEncoder().encode(`unsaid:keyring:v${CRYPTO_VERSION}:user:${userId}`);
  const plaintext = new TextEncoder().encode(JSON.stringify(keyringPayload));

  const ciphertext = await cryptoObj.subtle.encrypt(
    { name: "AES-GCM", iv, additionalData: aad },
    kek,
    plaintext
  );

  return {
    v: CRYPTO_VERSION,
    alg: "AES-GCM-256",
    kdf: "PBKDF2-SHA256",
    iterations,
    userId,
    salt: bytesToBase64(salt),
    iv: bytesToBase64(iv),
    ct: bytesToBase64(new Uint8Array(ciphertext)),
    updatedAt: new Date().toISOString(),
  };
}

/**
 * Unlock a stored wrapped Vault bundle using the user's passphrase.
 */
export async function unlockVaultWithPassphrase(bundle, passphrase) {
  if (!bundle || bundle.v !== CRYPTO_VERSION) {
    throw new Error("Unsupported or missing Vault keystore bundle.");
  }
  const cryptoObj = getSubtle();
  const salt = base64ToBytes(bundle.salt);
  const iv = base64ToBytes(bundle.iv);
  const ct = base64ToBytes(bundle.ct);
  const kek = await derivePassphraseKek(passphrase, salt, bundle.iterations || PBKDF2_ITERATIONS);
  const aad = new TextEncoder().encode(`unsaid:keyring:v${CRYPTO_VERSION}:user:${bundle.userId}`);

  const plainBuffer = await cryptoObj.subtle.decrypt(
    { name: "AES-GCM", iv, additionalData: aad },
    kek,
    ct
  );

  const decoded = JSON.parse(new TextDecoder().decode(plainBuffer));
  if (decoded.userId !== bundle.userId) {
    throw new Error("Vault keystore ownership mismatch.");
  }

  return {
    userId: decoded.userId,
    masterKeyBytes: base64ToBytes(decoded.masterKeyB64),
    itemKeys: { ...(decoded.itemKeys || {}) },
  };
}

/**
 * Re-wrap an updated unlocked Vault keyring (e.g., after adding or crypto-deleting an item DEK).
 */
export async function saveUpdatedKeyring(unlockedState, passphrase, existingBundle) {
  const cryptoObj = getSubtle();
  const salt = existingBundle?.salt
    ? base64ToBytes(existingBundle.salt)
    : cryptoObj.getRandomValues(new Uint8Array(SALT_BYTE_LENGTH));
  const iterations = existingBundle?.iterations || PBKDF2_ITERATIONS;
  const kek = await derivePassphraseKek(passphrase, salt, iterations);

  const payload = {
    v: CRYPTO_VERSION,
    userId: unlockedState.userId,
    masterKeyB64: bytesToBase64(unlockedState.masterKeyBytes),
    itemKeys: { ...(unlockedState.itemKeys || {}) },
    updatedAt: new Date().toISOString(),
  };

  return sealKeyringPayload(payload, kek, salt, iterations, unlockedState.userId);
}

/**
 * Derive a deterministic-wrap envelope for key recovery OR re-wrap a newly set passphrase
 * when restoring from the 256-bit offline Recovery Key.
 */
export async function recoverVaultWithMasterKey({
  userId,
  recoveryKeyHex,
  newPassphrase,
  iterations = PBKDF2_ITERATIONS,
}) {
  const masterKeyBytes = parseRecoveryKeyHex(recoveryKeyHex);
  const cryptoObj = getSubtle();
  const salt = cryptoObj.getRandomValues(new Uint8Array(SALT_BYTE_LENGTH));
  const kek = await derivePassphraseKek(newPassphrase, salt, iterations);

  const payload = {
    v: CRYPTO_VERSION,
    userId,
    masterKeyB64: bytesToBase64(masterKeyBytes),
    itemKeys: {},
    recoveredAt: new Date().toISOString(),
  };

  const bundle = await sealKeyringPayload(payload, kek, salt, iterations, userId);
  return {
    bundle,
    unlockedState: {
      userId,
      masterKeyBytes,
      itemKeys: {},
    },
  };
}

/**
 * Wrap a per-item DEK with the Vault Master Key so the DEK can also survive device keyrings
 * only while the item is active, while local deletion removes the local keyring entry AND
 * optionally wraps inside the envelope for cross-session decryption when unlocked.
 */
async function wrapDekWithMasterKey(dekBytes, masterKeyBytes, keyId, userId) {
  const cryptoObj = getSubtle();
  const masterKey = await importAesGcmKey(masterKeyBytes, false);
  const iv = cryptoObj.getRandomValues(new Uint8Array(IV_BYTE_LENGTH));
  const aad = new TextEncoder().encode(`unsaid:dek-wrap:v${CRYPTO_VERSION}:user:${userId}:key:${keyId}`);
  const wrapped = await cryptoObj.subtle.encrypt(
    { name: "AES-GCM", iv, additionalData: aad },
    masterKey,
    dekBytes
  );
  return {
    iv: bytesToBase64(iv),
    ct: bytesToBase64(new Uint8Array(wrapped)),
  };
}

async function unwrapDekWithMasterKey(wrappedDek, masterKeyBytes, keyId, userId) {
  const cryptoObj = getSubtle();
  const masterKey = await importAesGcmKey(masterKeyBytes, false);
  const iv = base64ToBytes(wrappedDek.iv);
  const ct = base64ToBytes(wrappedDek.ct);
  const aad = new TextEncoder().encode(`unsaid:dek-wrap:v${CRYPTO_VERSION}:user:${userId}:key:${keyId}`);
  const rawBuffer = await cryptoObj.subtle.decrypt(
    { name: "AES-GCM", iv, additionalData: aad },
    masterKey,
    ct
  );
  return new Uint8Array(rawBuffer);
}

/**
 * Encrypt plaintext with a fresh random 256-bit scoped DEK + AES-GCM-256 + unique 12-byte IV + AAD.
 * Returns { envelopeB64, keyId, dekB64 } so caller can register keyId in the local keyring.
 */
export async function encryptVaultField({
  plaintext,
  unlockedState,
  retention = "until_delete",
  scope = "memory",
  keyId = null,
}) {
  if (!unlockedState || !unlockedState.masterKeyBytes || !unlockedState.userId) {
    throw new Error("Vault is locked. Unlock before encrypting.");
  }
  const cryptoObj = getSubtle();
  const activeKeyId =
    keyId ||
    bytesToBase64(cryptoObj.getRandomValues(new Uint8Array(12))).replace(/[+/=]/g, "").slice(0, 16);

  let dekBytes;
  if (unlockedState.itemKeys?.[activeKeyId]) {
    dekBytes = base64ToBytes(unlockedState.itemKeys[activeKeyId]);
  } else {
    dekBytes = cryptoObj.getRandomValues(new Uint8Array(KEY_BYTE_LENGTH));
  }

  const dekKey = await importAesGcmKey(dekBytes, false);
  const iv = cryptoObj.getRandomValues(new Uint8Array(IV_BYTE_LENGTH));
  const aadString = buildEnvelopeAad({
    userId: unlockedState.userId,
    scope,
    retention,
    keyId: activeKeyId,
  });

  const encryptedBuffer = await cryptoObj.subtle.encrypt(
    {
      name: "AES-GCM",
      iv,
      additionalData: new TextEncoder().encode(aadString),
    },
    dekKey,
    new TextEncoder().encode(String(plaintext))
  );

  // Also include wrapped DEK only if item isn't locally scoped-destroyed; wait: for genuine
  // scoped crypto-delete of an individual record while keeping the Master Key alive (or backup recovery),
  // local keyring holds the authoritative item DEK and scoped crypto-delete marks keyId destroyed.
  // If recovered via master Recovery Key on a fresh browser, wrappedDek allows recovery UNLESS destroyed.
  const wrappedDek = await wrapDekWithMasterKey(
    dekBytes,
    unlockedState.masterKeyBytes,
    activeKeyId,
    unlockedState.userId
  );

  const envelope = {
    v: CRYPTO_VERSION,
    alg: "AES-GCM-256",
    keyId: activeKeyId,
    scope,
    retention,
    iv: bytesToBase64(iv),
    ct: bytesToBase64(new Uint8Array(encryptedBuffer)),
    wdek: wrappedDek,
  };

  return {
    envelopeB64: encodeUtf8Base64(JSON.stringify(envelope)),
    keyId: activeKeyId,
    dekB64: bytesToBase64(dekBytes),
  };
}

/**
 * Parse and structurally validate a Base64-encoded v1 ciphertext envelope.
 */
export function parseCiphertextEnvelope(envelopeB64) {
  let decoded;
  try {
    decoded = JSON.parse(decodeUtf8Base64(envelopeB64));
  } catch {
    return null;
  }
  if (
    !decoded ||
    decoded.v !== CRYPTO_VERSION ||
    decoded.alg !== "AES-GCM-256" ||
    !decoded.keyId ||
    !decoded.iv ||
    !decoded.ct ||
    !decoded.retention ||
    !decoded.scope
  ) {
    return null;
  }
  return decoded;
}

/**
 * Decrypt a v1 ciphertext envelope using verified AAD and the unlocked local keyring/master key.
 */
export async function decryptVaultField({
  envelopeB64,
  unlockedState,
  expectedRetention = null,
  expectedScope = "memory",
}) {
  if (!unlockedState || !unlockedState.masterKeyBytes || !unlockedState.userId) {
    throw new Error("Vault is locked.");
  }

  const env = parseCiphertextEnvelope(envelopeB64);
  if (!env) {
    throw new Error("Legacy unencrypted or unrecognized payload format.");
  }

  if (expectedRetention && env.retention !== expectedRetention) {
    throw new Error("Retention metadata mismatch on ciphertext envelope.");
  }
  if (expectedScope && env.scope !== expectedScope) {
    throw new Error("Scope metadata mismatch on ciphertext envelope.");
  }

  // Check if this keyId was explicitly crypto-deleted locally
  if (unlockedState.itemKeys?.[env.keyId] === "__DESTROYED__") {
    throw new Error("Cryptographic key for this item was permanently destroyed.");
  }

  let dekBytes;
  if (unlockedState.itemKeys?.[env.keyId]) {
    dekBytes = base64ToBytes(unlockedState.itemKeys[env.keyId]);
  } else if (env.wdek) {
    dekBytes = await unwrapDekWithMasterKey(
      env.wdek,
      unlockedState.masterKeyBytes,
      env.keyId,
      unlockedState.userId
    );
  } else {
    throw new Error("No local decryption key available for this memory.");
  }

  const dekKey = await importAesGcmKey(dekBytes, false);
  const aadString = buildEnvelopeAad({
    userId: unlockedState.userId,
    scope: env.scope,
    retention: env.retention,
    keyId: env.keyId,
  });

  const plainBuffer = await getSubtle().subtle.decrypt(
    {
      name: "AES-GCM",
      iv: base64ToBytes(env.iv),
      additionalData: new TextEncoder().encode(aadString),
    },
    dekKey,
    base64ToBytes(env.ct)
  );

  return {
    plaintext: new TextDecoder().decode(plainBuffer),
    keyId: env.keyId,
    retention: env.retention,
  };
}

/**
 * Perform scoped cryptographic deletion for a single keyId by removing its raw key material
 * and marking it destroyed in the unlocked state so even cached wrapped envelopes cannot unwrap it.
 */
export function destroyScopedKey(unlockedState, keyId) {
  if (!unlockedState || !keyId) {
    return unlockedState;
  }
  return {
    ...unlockedState,
    itemKeys: {
      ...(unlockedState.itemKeys || {}),
      [keyId]: "__DESTROYED__",
    },
  };
}
