"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ChevronDown,
  Clock,
  Edit3,
  KeyRound,
  Lock,
  ReceiptText,
  ShieldCheck,
  Trash2,
  Unlock,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import {
  clearAllVaultMemories,
  deleteMemoryItem,
  fetchLatestPrivacyReceipt,
  fetchMemories,
  fetchPrivacyLog,
  saveMemory,
  triggerPurgeExpiredMemories,
  updateMemoryItem,
} from "@/lib/api-client";
import { decryptVaultField, encryptVaultField, parseCiphertextEnvelope } from "@/lib/vault-crypto";
import { EmptyState, ErrorState, LoadingState } from "@/components/state-feedback";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, Label, Textarea } from "@/components/ui/input";

const CATEGORIES = ["Reflections", "Boundaries", "Grounding", "People"];
const RETENTION_LABELS = {
  "7_days": "Delete after 7 days",
  until_delete: "Keep until I delete",
  vault: "Keep safely in Vault",
};
const PASTEL_CYCLE = [
  "pastel-card-butter",
  "pastel-card-blush",
  "pastel-card-lilac",
  "pastel-card-mint",
];

export default function MemoryVaultPage() {
  const {
    token,
    isAuthenticated,
    hasVaultBundle,
    vaultUnlocked,
    vaultUnlockedState,
    setupVault,
    unlockVault,
    recoverVault,
    lockVault,
    registerItemKeyInKeyring,
    cryptoDestroyItemKey,
    cryptoDestroyMasterVault,
  } = useAuth();

  const [memories, setMemories] = useState([]);
  const [receipt, setReceipt] = useState(null);
  const [auditLog, setAuditLog] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [statusBanner, setStatusBanner] = useState("");

  // Key setup / unlock / recovery state
  const [passphrase, setPassphrase] = useState("");
  const [showRecoveryForm, setShowRecoveryForm] = useState(false);
  const [recoveryInput, setRecoveryInput] = useState("");
  const [recoveryNewPass, setRecoveryNewPass] = useState("");
  const [generatedRecoveryKey, setGeneratedRecoveryKey] = useState("");

  // Create entry state
  const [note, setNote] = useState("");
  const [category, setCategory] = useState("Reflections");
  const [retention, setRetention] = useState("until_delete");
  const [createConsentAck, setCreateConsentAck] = useState(false);

  // Edit entry state
  const [editingItem, setEditingItem] = useState(null);
  const [editNote, setEditNote] = useState("");
  const [editCategory, setEditCategory] = useState("Reflections");
  const [editRetention, setEditRetention] = useState("until_delete");

  // Selection & Accessible Confirmation Dialog state
  const [selectedIds, setSelectedIds] = useState([]);
  const [confirmDialog, setConfirmDialog] = useState(null);

  const loadVault = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoading(true);
    setError("");
    try {
      const [items, latestReceipt, events] = await Promise.all([
        fetchMemories(token),
        fetchLatestPrivacyReceipt(token),
        fetchPrivacyLog(token, 20),
      ]);

      const hydrated = await Promise.all(
        (items || []).map(async (item) => {
          const parsedEnv = parseCiphertextEnvelope(item.encrypted_data);
          if (!vaultUnlocked || !vaultUnlockedState) {
            return {
              ...item,
              status: parsedEnv ? "locked_v1" : "legacy_unencrypted",
              plaintext: null,
              categoryText: null,
              keyId: parsedEnv?.keyId || null,
            };
          }
          try {
            const plain = await decryptVaultField({
              envelopeB64: item.encrypted_data,
              unlockedState: vaultUnlockedState,
              expectedRetention: item.retention,
              expectedScope: "memory",
            });
            let catText = null;
            if (item.encrypted_category) {
              try {
                const decCat = await decryptVaultField({
                  envelopeB64: item.encrypted_category,
                  unlockedState: vaultUnlockedState,
                  expectedRetention: item.retention,
                  expectedScope: "category",
                });
                catText = decCat.plaintext;
              } catch {
                catText = null;
              }
            }
            return {
              ...item,
              status: "decrypted_v1",
              plaintext: plain.plaintext,
              categoryText: catText,
              keyId: plain.keyId,
            };
          } catch (decErr) {
            return {
              ...item,
              status: parsedEnv ? "undecryptable" : "legacy_unencrypted",
              plaintext: null,
              categoryText: null,
              keyId: parsedEnv?.keyId || null,
              decryptError: decErr?.message || "This note cannot be unlocked with the current key.",
            };
          }
        })
      );

      setMemories(hydrated);
      setReceipt(latestReceipt || null);
      setAuditLog(events || []);
    } catch (err) {
      setError(err?.message || "Could not load Memory Vault.");
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, token, vaultUnlocked, vaultUnlockedState]);

  useEffect(() => {
    loadVault();
  }, [loadVault]);

  const handleInitializeVault = async (event) => {
    event.preventDefault();
    setError("");
    setStatusBanner("");
    try {
      const { recoveryKey } = await setupVault(passphrase);
      setPassphrase("");
      setGeneratedRecoveryKey(recoveryKey);
      setStatusBanner("Vault password created. Save your backup Recovery Key shown below.");
    } catch (err) {
      setError(err?.message || "Could not create your Vault password.");
    }
  };

  const handleUnlockVault = async (event) => {
    event.preventDefault();
    setError("");
    setStatusBanner("");
    try {
      await unlockVault(passphrase);
      setPassphrase("");
      setStatusBanner("Vault unlocked. You can now read and save private notes.");
    } catch {
      setError("Wrong Vault password. Try again or use your backup Recovery Key.");
    }
  };

  const handleRecoverVault = async (event) => {
    event.preventDefault();
    setError("");
    setStatusBanner("");
    try {
      await recoverVault(recoveryInput, recoveryNewPass);
      setRecoveryInput("");
      setRecoveryNewPass("");
      setShowRecoveryForm(false);
      setStatusBanner("Vault restored with your new password.");
    } catch (err) {
      setError(err?.message || "Invalid recovery key or password.");
    }
  };

  const handleSave = async (event) => {
    event.preventDefault();
    const trimmed = note.trim();
    if (!trimmed) return;
    if (!isAuthenticated) {
      setError("Sign in first to save notes.");
      return;
    }
    if (!vaultUnlocked || !vaultUnlockedState) {
      setError("Unlock your Vault before saving a note.");
      return;
    }
    if (!createConsentAck) {
      setError("Please tick the permission box below before saving.");
      return;
    }

    setError("");
    setStatusBanner("");
    try {
      const encBody = await encryptVaultField({
        plaintext: trimmed,
        unlockedState: vaultUnlockedState,
        retention,
        scope: "memory",
      });
      await registerItemKeyInKeyring(encBody.keyId, encBody.dekB64);

      let encCat = null;
      if (category) {
        const catRes = await encryptVaultField({
          plaintext: category,
          unlockedState: {
            ...vaultUnlockedState,
            itemKeys: {
              ...(vaultUnlockedState.itemKeys || {}),
              [encBody.keyId]: encBody.dekB64,
            },
          },
          retention,
          scope: "category",
          keyId: encBody.keyId,
        });
        encCat = catRes.envelopeB64;
      }

      await saveMemory(token, {
        encrypted_data: encBody.envelopeB64,
        encrypted_category: encCat,
        retention,
      });
      setNote("");
      setCreateConsentAck(false);
      setStatusBanner("Note locked on your device and saved.");
      await loadVault();
    } catch (err) {
      setError(err?.message || "Could not save note right now.");
    }
  };

  const startEditItem = (item) => {
    setEditingItem(item);
    setEditNote(item.plaintext || "");
    setEditCategory(item.categoryText || "Reflections");
    setEditRetention(item.retention || "until_delete");
  };

  const handleSaveEdit = async (event) => {
    event.preventDefault();
    if (!editingItem || !isAuthenticated || !vaultUnlockedState) return;
    const trimmed = editNote.trim();
    if (!trimmed) return;

    setError("");
    try {
      const encBody = await encryptVaultField({
        plaintext: trimmed,
        unlockedState: vaultUnlockedState,
        retention: editRetention,
        scope: "memory",
      });
      await registerItemKeyInKeyring(encBody.keyId, encBody.dekB64);

      const encCat = await encryptVaultField({
        plaintext: editCategory,
        unlockedState: {
          ...vaultUnlockedState,
          itemKeys: {
            ...(vaultUnlockedState.itemKeys || {}),
            [encBody.keyId]: encBody.dekB64,
          },
        },
        retention: editRetention,
        scope: "category",
        keyId: encBody.keyId,
      });

      await updateMemoryItem(token, editingItem.id, {
        encrypted_data: encBody.envelopeB64,
        encrypted_category: encCat.envelopeB64,
        retention: editRetention,
      });
      setEditingItem(null);
      setStatusBanner("Note updated and locked safely.");
      await loadVault();
    } catch (err) {
      setError(err?.message || "Could not update this note.");
    }
  };

  const executeConfirmedDelete = async (useCryptoDeleteOverride = false) => {
    if (!confirmDialog || !isAuthenticated) return;
    setError("");
    try {
      const destroyKey = Boolean(useCryptoDeleteOverride || confirmDialog.useCryptoDelete);
      if (confirmDialog.kind === "single") {
        const { item } = confirmDialog;
        if (destroyKey && item.keyId) {
          await cryptoDestroyItemKey(item.keyId);
        }
        await deleteMemoryItem(token, item.id, destroyKey);
        setSelectedIds((prev) => prev.filter((x) => x !== item.id));
        setStatusBanner(
          destroyKey
            ? "Note deleted permanently from server and this device."
            : "Note deleted."
        );
      } else if (confirmDialog.kind === "bulk") {
        for (const item of confirmDialog.items) {
          if (destroyKey && item.keyId) {
            await cryptoDestroyItemKey(item.keyId);
          }
          await deleteMemoryItem(token, item.id, destroyKey);
        }
        setSelectedIds([]);
        setStatusBanner(`Deleted ${confirmDialog.items.length} note(s).`);
      } else if (confirmDialog.kind === "master_wipe") {
        await cryptoDestroyMasterVault();
        await clearAllVaultMemories(token, true);
        setGeneratedRecoveryKey("");
        setSelectedIds([]);
        setStatusBanner("All notes and your local Vault key have been deleted.");
      }
      setConfirmDialog(null);
      await loadVault();
    } catch (err) {
      setConfirmDialog(null);
      setError(err?.message || "Delete failed.");
    }
  };

  const handlePurgeExpired = async () => {
    if (!isAuthenticated) return;
    try {
      const res = await triggerPurgeExpiredMemories(token);
      setStatusBanner(`Cleaned up ${res?.purged_count || 0} expired note(s).`);
      await loadVault();
    } catch (err) {
      setError(err?.message || "Could not clean up expired notes.");
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8 py-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-6">
        <div>
          <p className="editorial-eyebrow text-[var(--lavender)]">
            Private Notes · {vaultUnlocked ? "Unlocked" : "Locked"}
          </p>
          <h1 className="mt-2 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-[52px]">
            Memory Vault
          </h1>
          <p className="mt-2 max-w-2xl text-base text-[var(--text-secondary)]">
            A password-locked space for thoughts you choose to keep. Only you can unlock and read these notes on your device.
          </p>
        </div>

        {vaultUnlocked ? (
          <Button type="button" variant="outline" size="sm" onClick={lockVault} className="gap-2">
            <Lock className="h-4 w-4" aria-hidden="true" />
            Lock Vault
          </Button>
        ) : null}
      </header>

      {error ? <ErrorState message={error} onRetry={loadVault} /> : null}
      {statusBanner ? (
        <div
          role="status"
          aria-live="polite"
          className="rounded-[var(--radius-sm)] border-l-2 border-[var(--sage)] bg-[var(--status-success-bg)] px-4 py-3 text-sm text-[var(--foreground)]"
        >
          {statusBanner}
        </div>
      ) : null}

      {/* One-time Recovery Key */}
      {generatedRecoveryKey ? (
        <section className="space-y-4 rounded-[var(--radius-md)] border border-[var(--status-urgent-border)] bg-[var(--status-urgent-bg)] p-6">
          <div className="flex items-center gap-2 text-base font-medium text-[var(--warm-clay)]">
            <KeyRound className="h-5 w-5" aria-hidden="true" />
            <span>Save your backup Recovery Key (shown once)</span>
          </div>
          <p className="text-sm text-[var(--text-secondary)]">
            Keep this key somewhere safe offline. If you ever forget your Vault password, this key is the only way to reopen your saved notes.
          </p>
          <pre className="overflow-x-auto rounded-[var(--radius-sm)] bg-[var(--surface-input)] p-4 font-mono text-sm text-[var(--foreground)]">
            {generatedRecoveryKey}
          </pre>
          <div className="flex flex-wrap gap-3">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => navigator.clipboard?.writeText(generatedRecoveryKey)}
            >
              Copy key
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => setGeneratedRecoveryKey("")}>
              I saved it — hide
            </Button>
          </div>
        </section>
      ) : null}

      {/* Step 1: Sign-in check / Lock screen / Write Note Composer */}
      {!isAuthenticated ? (
        <EmptyState
          title="Sign in to open your Memory Vault"
          description="Your saved notes belong strictly to your account."
        />
      ) : !vaultUnlocked ? (
        <section className="pastel-composer-card max-w-lg space-y-5 rounded-[var(--radius-lg)] border border-[var(--border-hairline)] p-6 shadow-[var(--shadow-ambient)] sm:p-8">
          <div className="flex items-center gap-2.5">
            {hasVaultBundle ? (
              <Unlock className="h-5 w-5 text-[var(--lavender)]" aria-hidden="true" />
            ) : (
              <ShieldCheck className="h-5 w-5 text-[var(--sage)]" aria-hidden="true" />
            )}
            <h2 className="font-editorial text-3xl text-[var(--foreground)]">
              {hasVaultBundle ? "Unlock your Vault" : "Set a Vault password"}
            </h2>
          </div>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            {hasVaultBundle
              ? "Enter your Vault password to read or add private notes."
              : "Pick an 8+ character password just for your private notes. Even our server cannot read what you save here."}
          </p>

          {!showRecoveryForm ? (
            <form
              onSubmit={hasVaultBundle ? handleUnlockVault : handleInitializeVault}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="vault-passphrase">Vault password (8+ characters)</Label>
                <Input
                  id="vault-passphrase"
                  type="password"
                  value={passphrase}
                  onChange={(e) => setPassphrase(e.target.value)}
                  placeholder="Enter Vault password..."
                  minLength={8}
                  required
                />
              </div>
              <div className="flex flex-wrap items-center gap-4 pt-1">
                <Button type="submit">
                  {hasVaultBundle ? "Unlock Notes" : "Create Vault Password"}
                </Button>
                <button
                  type="button"
                  onClick={() => setShowRecoveryForm(true)}
                  className="text-sm text-[var(--lavender)] hover:underline cursor-pointer"
                >
                  Forgot password? Use Recovery Key
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleRecoverVault} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="recovery-key-input">Backup Recovery Key</Label>
                <Input
                  id="recovery-key-input"
                  value={recoveryInput}
                  onChange={(e) => setRecoveryInput(e.target.value)}
                  placeholder="Paste your 64-character Recovery Key..."
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="recovery-new-pass">New Vault password (8+ characters)</Label>
                <Input
                  id="recovery-new-pass"
                  type="password"
                  value={recoveryNewPass}
                  onChange={(e) => setRecoveryNewPass(e.target.value)}
                  minLength={8}
                  required
                />
              </div>
              <div className="flex flex-wrap gap-3">
                <Button type="submit">Restore &amp; Unlock</Button>
                <Button type="button" variant="ghost" onClick={() => setShowRecoveryForm(false)}>
                  Back
                </Button>
              </div>
            </form>
          )}
        </section>
      ) : (
        <form
          onSubmit={handleSave}
          className="pastel-composer-card space-y-5 rounded-[var(--radius-lg)] border border-[var(--border-hairline)] p-6 shadow-[var(--shadow-ambient)] sm:p-7"
        >
          <div className="space-y-1">
            <h2 className="font-editorial text-3xl text-[var(--foreground)]">
              Write a private note
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              Locked on this device before saving. You control what stays and when it expires.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="vault-note">Your note</Label>
            <Textarea
              id="vault-note"
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Write something you want to remember or revisit..."
              className="w-full rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] p-4 text-base leading-relaxed text-[var(--foreground)] placeholder:text-[var(--text-muted)]"
            />
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2.5">
              <span className="editorial-eyebrow">Folder</span>
              <div className="flex flex-wrap gap-2">
                {CATEGORIES.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setCategory(cat)}
                    aria-pressed={category === cat}
                    className="pastel-option-pill pastel-pill-mint text-sm cursor-pointer"
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2.5">
              <span className="editorial-eyebrow">Keep for</span>
              <div className="flex flex-wrap gap-2">
                {Object.entries(RETENTION_LABELS).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setRetention(id)}
                    aria-pressed={retention === id}
                    className="pastel-option-pill text-sm cursor-pointer"
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <label className="flex cursor-pointer items-start gap-3 text-sm text-[var(--text-secondary)]">
            <input
              type="checkbox"
              checked={createConsentAck}
              onChange={(e) => setCreateConsentAck(e.target.checked)}
              className="mt-1"
            />
            <span>
              Save this note privately to my Vault (<strong>{RETENTION_LABELS[retention]}</strong>).
            </span>
          </label>

          <Button type="submit" disabled={!note.trim() || !createConsentAck}>
            Save Note
          </Button>
        </form>
      )}

      {/* Step 2: Saved Notes List (Shown immediately when signed in) */}
      {loading ? <LoadingState title="Loading your notes..." /> : null}

      {isAuthenticated && memories.length === 0 && !loading ? (
        <EmptyState
          title="No saved notes yet"
          description="Nothing is saved automatically. Notes you write and save above will appear here."
        />
      ) : null}

      {isAuthenticated && memories.length > 0 ? (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-editorial text-3xl text-[var(--foreground)]">
              Your saved notes ({memories.length})
            </h2>
            {selectedIds.length > 0 ? (
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <Button
                  type="button"
                  variant="clay"
                  size="sm"
                  onClick={() =>
                    setConfirmDialog({
                      kind: "bulk",
                      items: memories.filter((m) => selectedIds.includes(m.id)),
                      useCryptoDelete: false,
                    })
                  }
                >
                  Delete selected ({selectedIds.length})
                </Button>
              </div>
            ) : null}
          </div>

          <div className="space-y-4">
            {memories.map((item, idx) => {
              const isSelected = selectedIds.includes(item.id);
              const isEditing = editingItem?.id === item.id;
              const cardPastelClass = PASTEL_CYCLE[idx % PASTEL_CYCLE.length];
              const dateObj = new Date(item.created_at);
              const monthDay = Number.isNaN(dateObj.getTime())
                ? "Note"
                : dateObj.toLocaleDateString(undefined, { month: "short", day: "2-digit" });

              return (
                <article
                  key={item.id}
                  className={`${cardPastelClass} rounded-[var(--radius-lg)] border border-[var(--border-hairline)] bg-[var(--surface)]/75 p-5 transition-colors hover:border-[var(--border-subtle)]`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="flex flex-1 items-start gap-4">
                      <input
                        type="checkbox"
                        aria-label={`Select note ${item.id}`}
                        checked={isSelected}
                        onChange={() =>
                          setSelectedIds((prev) =>
                            prev.includes(item.id)
                              ? prev.filter((x) => x !== item.id)
                              : [...prev, item.id]
                          )
                        }
                        className="mt-2"
                      />

                      <div className="min-w-[60px] border-r border-[var(--border-hairline)] pr-3 text-center">
                        <p className="pastel-card-title font-editorial text-xl text-[var(--warm-clay)]">
                          {monthDay}
                        </p>
                        <p className="pastel-card-sub text-xs text-[var(--text-secondary)]">
                          {item.retention === "7_days" ? "7 days" : "Kept"}
                        </p>
                      </div>

                      <div className="flex-1 space-y-1.5">
                        <p className="pastel-card-sub text-sm font-medium text-[var(--text-secondary)]">
                          {item.categoryText ? `${item.categoryText} · ` : ""}
                          {item.status === "decrypted_v1"
                            ? "Unlocked on this device"
                            : item.status === "locked_v1"
                            ? "Locked — enter your Vault password above to read"
                            : item.status === "undecryptable"
                            ? "Key unavailable on this device"
                            : "Saved note"}
                        </p>

                        {!isEditing ? (
                          <p className="pastel-card-title max-w-prose text-base leading-relaxed text-[var(--foreground)]">
                            {item.plaintext !== null
                              ? item.plaintext
                              : item.decryptError || "Note is locked."}
                          </p>
                        ) : (
                          <form onSubmit={handleSaveEdit} className="mt-2 space-y-3">
                            <Textarea
                              rows={3}
                              value={editNote}
                              onChange={(e) => setEditNote(e.target.value)}
                              caretClassName="left-3 top-[13px]"
                              idlePaddingClass="pl-[17px]"
                              className="w-full min-w-[240px] rounded-[var(--radius-sm)] border border-[var(--border-strong)] bg-[var(--surface-input)] p-3 text-base text-[var(--foreground)]"
                            />
                            <div className="flex flex-wrap gap-3 text-sm">
                              <select
                                value={editCategory}
                                onChange={(e) => setEditCategory(e.target.value)}
                                aria-label="Edit folder"
                                className="rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] px-3 py-1.5 text-[var(--foreground)]"
                              >
                                {CATEGORIES.map((c) => (
                                  <option key={c} value={c}>{c}</option>
                                ))}
                              </select>
                              <select
                                value={editRetention}
                                onChange={(e) => setEditRetention(e.target.value)}
                                aria-label="Edit how long to keep"
                                className="rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] px-3 py-1.5 text-[var(--foreground)]"
                              >
                                <option value="7_days">Delete after 7 days</option>
                                <option value="until_delete">Keep until I delete</option>
                                <option value="vault">Keep safely in Vault</option>
                              </select>
                              <Button type="submit" size="sm">Save changes</Button>
                              <Button type="button" variant="ghost" size="sm" onClick={() => setEditingItem(null)}>
                                Cancel
                              </Button>
                            </div>
                          </form>
                        )}
                      </div>
                    </div>

                    {!isEditing ? (
                      <div className="flex items-center gap-3 text-sm">
                        {item.status === "decrypted_v1" ? (
                          <button
                            type="button"
                            aria-label={`Edit note ${item.id}`}
                            onClick={() => startEditItem(item)}
                            className="pastel-card-title inline-flex items-center gap-1.5 font-medium text-[var(--lavender)] hover:underline cursor-pointer"
                          >
                            <Edit3 className="h-4 w-4" aria-hidden="true" />
                            Edit
                          </button>
                        ) : null}
                        <button
                          type="button"
                          aria-label={`Delete note ${item.id}`}
                          onClick={() =>
                            setConfirmDialog({
                              kind: "single",
                              item,
                              useCryptoDelete: false,
                            })
                          }
                          className="pastel-card-sub inline-flex items-center gap-1 p-1.5 text-[var(--text-secondary)] hover:text-[var(--warm-clay)] cursor-pointer"
                        >
                          <Trash2 className="h-4 w-4" aria-hidden="true" />
                          <span>Delete</span>
                        </button>
                      </div>
                    ) : null}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      ) : null}

      {/* Step 3: Clean Expandable Privacy Summary, Receipts & Advanced Controls */}
      <details className="pastel-option-box space-y-5">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-base font-medium text-[var(--foreground)]">
          <span className="flex items-center gap-2.5">
            <ReceiptText className="h-4 w-4 text-[var(--sage)]" aria-hidden="true" />
            <span>How your privacy works &amp; Vault activity</span>
          </span>
          <ChevronDown className="h-4 w-4 text-[var(--text-secondary)]" aria-hidden="true" />
        </summary>

        <div className="mt-5 space-y-5 border-t border-[var(--border-hairline)] pt-5 text-sm leading-relaxed text-[var(--text-secondary)]">
          <p>
            <strong className="text-[var(--foreground)]">Stored Ciphertext vs Cloud Inference:</strong>{" "}
            Your notes are encrypted inside your browser (Web Crypto AES-GCM-256) before saving — the server database never receives your Vault password or keys. If you manually choose a note to include in a Cloud AI chat (Gemini, Groq, or NVIDIA), only that chosen note is unlocked for that single message.
          </p>

          {isAuthenticated && receipt ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-[var(--foreground)]">
                  Recent activity (last 24 hours)
                </p>
                <button
                  type="button"
                  onClick={handlePurgeExpired}
                  className="inline-flex items-center gap-1.5 text-sm text-[var(--lavender)] hover:underline cursor-pointer"
                >
                  <Clock className="h-4 w-4" aria-hidden="true" />
                  Clean up expired notes
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                <ReceiptMetric label="Saved" value={receipt.stored_count} />
                <ReceiptMetric label="Deleted" value={receipt.deleted_count} />
                <ReceiptMetric label="Permanent wipe" value={receipt.crypto_deleted_count || 0} />
                <ReceiptMetric label="Auto-expired" value={receipt.expired_count} />
                <ReceiptMetric label="Cleared chats" value={receipt.session_discarded_count || 0} />
              </div>

              {auditLog.length > 0 ? (
                <div className="max-h-40 divide-y divide-[var(--border-hairline)] overflow-y-auto pr-1 text-xs font-mono">
                  {auditLog.map((ev) => (
                    <div key={ev.id} className="flex flex-wrap justify-between py-2">
                      <span className="text-[var(--foreground)]">
                        {ev.event_type} ({ev.item_count})
                      </span>
                      <span className="text-[var(--text-muted)]">
                        {ev.inference_location} · external: {ev.shared_externally ? "yes" : "no"}
                      </span>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}

          {isAuthenticated && memories.length > 0 ? (
            <div className="border-t border-[var(--border-hairline)] pt-4">
              <button
                type="button"
                onClick={() => setConfirmDialog({ kind: "master_wipe" })}
                className="text-sm font-medium text-[var(--warm-clay)] hover:underline cursor-pointer"
              >
                Delete all notes &amp; reset Vault key on this device
              </button>
            </div>
          ) : null}
        </div>
      </details>

      {/* Accessible Confirmation Dialog for Destructive Vault Operations */}
      <Dialog open={Boolean(confirmDialog)} onOpenChange={(open) => !open && setConfirmDialog(null)}>
        <DialogContent>
          <DialogTitle>
            {confirmDialog?.kind === "master_wipe"
              ? "Delete all notes & reset Vault?"
              : "Delete this note?"}
          </DialogTitle>
          <DialogDescription className="mt-2 leading-relaxed">
            {confirmDialog?.kind === "master_wipe"
              ? "This deletes every saved note from the server and removes your local encryption key from this browser. Without your offline Recovery Key, old backups cannot be reopened."
              : "This deletes the note from the server. You can also wipe its local key from this device so even old server backups stay unreadable."}
          </DialogDescription>
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <DialogClose asChild>
              <Button variant="ghost">Cancel</Button>
            </DialogClose>
            {confirmDialog?.kind !== "master_wipe" ? (
              <Button variant="secondary" onClick={() => executeConfirmedDelete(false)}>
                Delete note
              </Button>
            ) : null}
            <Button variant="clay" onClick={() => executeConfirmedDelete(true)}>
              {confirmDialog?.kind === "master_wipe"
                ? "Delete everything"
                : "Delete & wipe device key"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ReceiptMetric({ label, value }) {
  return (
    <div className="pastel-option-box text-center sm:text-left">
      <p className="font-editorial text-2xl text-[var(--foreground)]">{value}</p>
      <p className="text-xs text-[var(--text-secondary)]">{label}</p>
    </div>
  );
}
