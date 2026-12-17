import test from "node:test";
import assert from "node:assert/strict";

import {
  base64ToBytes,
  bytesToBase64,
  decryptVaultField,
  destroyScopedKey,
  encryptVaultField,
  initializeVaultKeystore,
  parseCiphertextEnvelope,
  recoverVaultWithMasterKey,
  saveUpdatedKeyring,
  unlockVaultWithPassphrase,
} from "../src/lib/vault-crypto.js";

test("Web Crypto AES-GCM encrypt/decrypt round-trip with verified AAD and unique IVs", async () => {
  const { unlockedState } = await initializeVaultKeystore({
    userId: "user-123",
    passphrase: "synthetic-passphrase-99",
    iterations: 1000,
  });

  const enc1 = await encryptVaultField({
    plaintext: "Quiet evening breath work felt steadying.",
    unlockedState,
    retention: "7_days",
    scope: "memory",
  });
  const enc2 = await encryptVaultField({
    plaintext: "Quiet evening breath work felt steadying.",
    unlockedState,
    retention: "7_days",
    scope: "memory",
  });

  // Register item DEK in state
  unlockedState.itemKeys[enc1.keyId] = enc1.dekB64;

  const env1 = parseCiphertextEnvelope(enc1.envelopeB64);
  const env2 = parseCiphertextEnvelope(enc2.envelopeB64);

  assert.equal(env1.v, 1);
  assert.equal(env1.alg, "AES-GCM-256");
  assert.equal(base64ToBytes(env1.iv).length, 12);
  // Unique nonces per encryption call even on identical text
  assert.notEqual(env1.iv, env2.iv);
  assert.notEqual(enc1.envelopeB64, enc2.envelopeB64);

  // Envelope must never contain plaintext words
  const decodedJsonStr = new TextDecoder().decode(base64ToBytes(enc1.envelopeB64));
  assert.equal(decodedJsonStr.includes("Quiet evening breath"), false);

  const decrypted = await decryptVaultField({
    envelopeB64: enc1.envelopeB64,
    unlockedState,
    expectedRetention: "7_days",
    expectedScope: "memory",
  });
  assert.equal(decrypted.plaintext, "Quiet evening breath work felt steadying.");
});

test("Ciphertext or authenticated metadata (AAD) tampering fails AES-GCM authentication", async () => {
  const { unlockedState } = await initializeVaultKeystore({
    userId: "user-abc",
    passphrase: "synthetic-passphrase-99",
    iterations: 1000,
  });

  const enc = await encryptVaultField({
    plaintext: "Private reflection line",
    unlockedState,
    retention: "vault",
    scope: "memory",
  });
  unlockedState.itemKeys[enc.keyId] = enc.dekB64;

  // 1. Flip a byte in ciphertext -> OperationError
  const env = parseCiphertextEnvelope(enc.envelopeB64);
  const ctBytes = base64ToBytes(env.ct);
  ctBytes[0] ^= 0xff;
  const tamperedCtEnv = { ...env, ct: bytesToBase64(ctBytes) };
  const tamperedB64 = bytesToBase64(new TextEncoder().encode(JSON.stringify(tamperedCtEnv)));

  await assert.rejects(() =>
    decryptVaultField({
      envelopeB64: tamperedB64,
      unlockedState,
      expectedRetention: "vault",
      expectedScope: "memory",
    })
  );

  // 2. Mutate retention field -> AAD tag check rejects
  const tamperedAadEnv = { ...env, retention: "7_days" };
  const tamperedAadB64 = bytesToBase64(new TextEncoder().encode(JSON.stringify(tamperedAadEnv)));
  await assert.rejects(() =>
    decryptVaultField({
      envelopeB64: tamperedAadB64,
      unlockedState,
      expectedScope: "memory",
    })
  );

  // 3. Cross-user unauthorized decryption attempt fails AAD / unwrap check
  const { unlockedState: otherUserState } = await initializeVaultKeystore({
    userId: "other-user-xyz",
    passphrase: "another-passphrase-99",
    iterations: 1000,
  });
  await assert.rejects(() =>
    decryptVaultField({
      envelopeB64: enc.envelopeB64,
      unlockedState: otherUserState,
      expectedScope: "memory",
    })
  );
});

test("Passphrase unwrap, wrong passphrase failure, Recovery Key restoration, and scoped crypto-delete", async () => {
  const init = await initializeVaultKeystore({
    userId: "user-rec",
    passphrase: "correct-vault-passphrase",
    iterations: 1000,
  });

  const itemA = await encryptVaultField({
    plaintext: "Memory A — keep",
    unlockedState: init.unlockedState,
    retention: "vault",
  });
  init.unlockedState.itemKeys[itemA.keyId] = itemA.dekB64;

  const itemB = await encryptVaultField({
    plaintext: "Memory B — crypto-delete target",
    unlockedState: init.unlockedState,
    retention: "until_delete",
  });
  init.unlockedState.itemKeys[itemB.keyId] = itemB.dekB64;

  // Save & unlock with passphrase
  const savedBundle = await saveUpdatedKeyring(
    init.unlockedState,
    "correct-vault-passphrase",
    init.bundle
  );
  await assert.rejects(() => unlockVaultWithPassphrase(savedBundle, "wrong-passphrase"));
  const reopened = await unlockVaultWithPassphrase(savedBundle, "correct-vault-passphrase");

  // Scoped crypto-delete ONLY item B
  const afterDeleteState = destroyScopedKey(reopened, itemB.keyId);
  await assert.rejects(
    () =>
      decryptVaultField({
        envelopeB64: itemB.envelopeB64,
        unlockedState: afterDeleteState,
      }),
    /permanently destroyed/i
  );

  // Sibling Item A remains decryptable
  const decryptedA = await decryptVaultField({
    envelopeB64: itemA.envelopeB64,
    unlockedState: afterDeleteState,
  });
  assert.equal(decryptedA.plaintext, "Memory A — keep");

  // Recovery Key restores access cleanly with a new passphrase
  const recovered = await recoverVaultWithMasterKey({
    userId: "user-rec",
    recoveryKeyHex: init.recoveryKey,
    newPassphrase: "brand-new-passphrase",
    iterations: 1000,
  });
  const recoveredA = await decryptVaultField({
    envelopeB64: itemA.envelopeB64,
    unlockedState: recovered.unlockedState,
  });
  assert.equal(recoveredA.plaintext, "Memory A — keep");
});
