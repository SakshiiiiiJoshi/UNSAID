"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  fetchCurrentUser,
  fetchHealth,
  loginUser,
  registerUser,
  updateUserPreferences,
} from "@/lib/api-client";
import {
  destroyScopedKey,
  initializeVaultKeystore,
  recoverVaultWithMasterKey,
  saveUpdatedKeyring,
  unlockVaultWithPassphrase,
} from "@/lib/vault-crypto";
import {
  deleteWrappedVaultBundle,
  loadWrappedVaultBundle,
  saveWrappedVaultBundle,
} from "@/lib/vault-storage";

const SESSION_TOKEN_KEY = "unsaid_session_token";
const SESSION_ONBOARDED_KEY = "unsaid_onboarded";
const SESSION_PROVIDER_KEY = "unsaid_ai_provider";
const SESSION_MODE_KEY = "unsaid_atmosphere_mode";
const SESSION_REDUCE_MOTION_KEY = "unsaid_reduce_motion";
const SESSION_TEXT_SCALE_KEY = "unsaid_text_scale";
const SESSION_THEME_KEY = "unsaid_color_theme";

const AuthContext = createContext(null);

function readSessionValue(key, fallback = null) {
  if (typeof window === "undefined") {
    return fallback;
  }
  try {
    const val = window.sessionStorage.getItem(key);
    return val !== null ? val : fallback;
  } catch {
    return fallback;
  }
}

function writeSessionValue(key, value) {
  if (typeof window === "undefined") {
    return;
  }
  try {
    if (value === null || value === undefined || value === "") {
      window.sessionStorage.removeItem(key);
    } else {
      window.sessionStorage.setItem(key, String(value));
    }
  } catch {
    // Ignore restricted sessionStorage errors.
  }
}

export function AuthProvider({ children }) {
  const router = useRouter();
  const [token, setToken] = useState(null);
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [isOffline, setIsOffline] = useState(false);
  const [backendReachable, setBackendReachable] = useState(true);
  const [reduceMotion, setReduceMotionState] = useState(false);
  const [textReadability, setTextReadabilityState] = useState("comfortable");
  const [colorTheme, setColorThemeState] = useState("pastel");
  const [atmosphereMode, setAtmosphereModeState] = useState("auto");
  const [selectedProvider, setSelectedProviderState] = useState("ollama");
  const [onboarded, setOnboardedState] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);

  // Client-side Vault crypto state (key material lives strictly in React memory while unlocked)
  const [vaultBundle, setVaultBundle] = useState(null);
  const [vaultUnlockedState, setVaultUnlockedState] = useState(null);
  const [vaultPassphraseMem, setVaultPassphraseMem] = useState(null);

  const applyMotionAttribute = useCallback((reduced) => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-reduce-motion", reduced ? "true" : "false");
    }
  }, []);

  const applyTextScaleAttribute = useCallback((scale) => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-text-scale", scale || "comfortable");
    }
  }, []);

  const applyThemeAttributes = useCallback((theme) => {
    if (typeof document !== "undefined") {
      const normalized = theme === "pastel" ? "pastel" : "obsidian";
      document.documentElement.setAttribute("data-theme", normalized);
      document.documentElement.style.colorScheme = "dark";
      document.documentElement.classList.add("dark");
    }
  }, []);

  const setReduceMotion = useCallback(
    (value) => {
      const next = Boolean(value);
      setReduceMotionState(next);
      writeSessionValue(SESSION_REDUCE_MOTION_KEY, next ? "true" : "false");
      applyMotionAttribute(next);
    },
    [applyMotionAttribute]
  );

  const setTextReadability = useCallback(
    (scale) => {
      const next = scale === "relaxed" ? "relaxed" : "comfortable";
      setTextReadabilityState(next);
      writeSessionValue(SESSION_TEXT_SCALE_KEY, next);
      applyTextScaleAttribute(next);
    },
    [applyTextScaleAttribute]
  );

  const setColorTheme = useCallback(
    (theme) => {
      const next = theme === "pastel" ? "pastel" : "obsidian";
      setColorThemeState(next);
      writeSessionValue(SESSION_THEME_KEY, next);
      applyThemeAttributes(next);
    },
    [applyThemeAttributes]
  );

  const toggleColorTheme = useCallback(() => {
    setColorTheme(colorTheme === "pastel" ? "obsidian" : "pastel");
  }, [colorTheme, setColorTheme]);

  const setAtmosphereMode = useCallback((mode) => {
    const next = mode || "auto";
    setAtmosphereModeState(next);
    writeSessionValue(SESSION_MODE_KEY, next);
  }, []);

  const setSelectedProvider = useCallback((provider) => {
    const next = provider || "ollama";
    setSelectedProviderState(next);
    writeSessionValue(SESSION_PROVIDER_KEY, next);
  }, []);

  const setOnboarded = useCallback((value) => {
    const next = Boolean(value);
    setOnboardedState(next);
    writeSessionValue(SESSION_ONBOARDED_KEY, next ? "true" : "false");
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      await fetchHealth();
      setBackendReachable(true);
    } catch (error) {
      if (error instanceof ApiError && error.isOffline) {
        setBackendReachable(false);
      }
    }
  }, []);

  const refreshVaultBundleStatus = useCallback(async (userId) => {
    if (!userId) {
      setVaultBundle(null);
      return null;
    }
    try {
      const stored = await loadWrappedVaultBundle(userId);
      setVaultBundle(stored);
      return stored;
    } catch {
      setVaultBundle(null);
      return null;
    }
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") {
      return undefined;
    }

    const handleOnline = () => {
      setIsOffline(false);
      refreshHealth();
    };
    const handleOffline = () => {
      setIsOffline(true);
      setBackendReachable(false);
    };

    setIsOffline(!window.navigator.onLine);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    const savedReduce = readSessionValue(SESSION_REDUCE_MOTION_KEY, "false") === "true";
    const systemPrefersReduced =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const effectiveReduce = savedReduce || systemPrefersReduced;
    setReduceMotionState(effectiveReduce);
    applyMotionAttribute(effectiveReduce);

    const savedScale = readSessionValue(SESSION_TEXT_SCALE_KEY, "comfortable");
    setTextReadabilityState(savedScale);
    applyTextScaleAttribute(savedScale);

    const savedTheme = readSessionValue(SESSION_THEME_KEY, "pastel") === "obsidian" ? "obsidian" : "pastel";
    setColorThemeState(savedTheme);
    applyThemeAttributes(savedTheme);

    setAtmosphereModeState(readSessionValue(SESSION_MODE_KEY, "auto"));
    setSelectedProviderState(readSessionValue(SESSION_PROVIDER_KEY, "ollama"));
    setOnboardedState(readSessionValue(SESSION_ONBOARDED_KEY, "false") === "true");

    const existingToken = readSessionValue(SESSION_TOKEN_KEY, null);
    if (!existingToken) {
      setAuthLoading(false);
      refreshHealth();
      return () => {
        window.removeEventListener("online", handleOnline);
        window.removeEventListener("offline", handleOffline);
      };
    }

    setToken(existingToken);
    fetchCurrentUser(existingToken)
      .then((profile) => {
        setUser(profile);
        if (profile?.preferred_mode) {
          setAtmosphereModeState(profile.preferred_mode);
        }
        setBackendReachable(true);
        refreshVaultBundleStatus(profile?.id);
      })
      .catch((error) => {
        if (error instanceof ApiError && error.status === 401) {
          writeSessionValue(SESSION_TOKEN_KEY, null);
          setToken(null);
          setUser(null);
        } else if (error instanceof ApiError && error.isOffline) {
          setBackendReachable(false);
        }
      })
      .finally(() => {
        setAuthLoading(false);
      });

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [applyMotionAttribute, applyTextScaleAttribute, applyThemeAttributes, refreshHealth, refreshVaultBundleStatus]);

  const lockVault = useCallback(() => {
    setVaultUnlockedState(null);
    setVaultPassphraseMem(null);
  }, []);

  const setupVault = useCallback(
    async (passphrase) => {
      if (!user?.id) {
        throw new Error("Sign in before initializing your encrypted Vault.");
      }
      const { bundle, unlockedState, recoveryKey } = await initializeVaultKeystore({
        userId: user.id,
        passphrase,
      });
      await saveWrappedVaultBundle(bundle);
      setVaultBundle(bundle);
      setVaultUnlockedState(unlockedState);
      setVaultPassphraseMem(passphrase);
      return { recoveryKey };
    },
    [user?.id]
  );

  const unlockVault = useCallback(
    async (passphrase) => {
      if (!user?.id) {
        throw new Error("Sign in to unlock your Vault.");
      }
      const bundle = vaultBundle || (await loadWrappedVaultBundle(user.id));
      if (!bundle) {
        throw new Error("No local Vault keystore exists yet on this device.");
      }
      const unlocked = await unlockVaultWithPassphrase(bundle, passphrase);
      setVaultBundle(bundle);
      setVaultUnlockedState(unlocked);
      setVaultPassphraseMem(passphrase);
      return unlocked;
    },
    [user?.id, vaultBundle]
  );

  const recoverVault = useCallback(
    async (recoveryKeyHex, newPassphrase) => {
      if (!user?.id) {
        throw new Error("Sign in before recovering your Vault.");
      }
      const { bundle, unlockedState } = await recoverVaultWithMasterKey({
        userId: user.id,
        recoveryKeyHex,
        newPassphrase,
      });
      await saveWrappedVaultBundle(bundle);
      setVaultBundle(bundle);
      setVaultUnlockedState(unlockedState);
      setVaultPassphraseMem(newPassphrase);
      return unlockedState;
    },
    [user?.id]
  );

  const registerItemKeyInKeyring = useCallback(
    async (keyId, dekB64) => {
      if (!vaultUnlockedState || !vaultPassphraseMem) return;
      const updatedState = {
        ...vaultUnlockedState,
        itemKeys: {
          ...(vaultUnlockedState.itemKeys || {}),
          [keyId]: dekB64,
        },
      };
      const updatedBundle = await saveUpdatedKeyring(updatedState, vaultPassphraseMem, vaultBundle);
      await saveWrappedVaultBundle(updatedBundle);
      setVaultBundle(updatedBundle);
      setVaultUnlockedState(updatedState);
    },
    [vaultBundle, vaultPassphraseMem, vaultUnlockedState]
  );

  const cryptoDestroyItemKey = useCallback(
    async (keyId) => {
      if (!vaultUnlockedState || !vaultPassphraseMem || !keyId) return;
      const updatedState = destroyScopedKey(vaultUnlockedState, keyId);
      const updatedBundle = await saveUpdatedKeyring(updatedState, vaultPassphraseMem, vaultBundle);
      await saveWrappedVaultBundle(updatedBundle);
      setVaultBundle(updatedBundle);
      setVaultUnlockedState(updatedState);
    },
    [vaultBundle, vaultPassphraseMem, vaultUnlockedState]
  );

  const cryptoDestroyMasterVault = useCallback(async () => {
    if (user?.id) {
      await deleteWrappedVaultBundle(user.id);
    }
    setVaultBundle(null);
    setVaultUnlockedState(null);
    setVaultPassphraseMem(null);
  }, [user?.id]);

  const login = useCallback(
    async (username, password) => {
      const tokenRes = await loginUser(username, password);
      writeSessionValue(SESSION_TOKEN_KEY, tokenRes.access_token);
      setToken(tokenRes.access_token);
      const profile = await fetchCurrentUser(tokenRes.access_token);
      setUser(profile);
      if (profile?.preferred_mode) {
        setAtmosphereModeState(profile.preferred_mode);
        writeSessionValue(SESSION_MODE_KEY, profile.preferred_mode);
      }
      setBackendReachable(true);
      await refreshVaultBundleStatus(profile?.id);
      return profile;
    },
    [refreshVaultBundleStatus]
  );

  const register = useCallback(
    async (username, password) => {
      await registerUser(username, password);
      return login(username, password);
    },
    [login]
  );

  const logout = useCallback(() => {
    writeSessionValue(SESSION_TOKEN_KEY, null);
    setToken(null);
    setUser(null);
    setVaultBundle(null);
    lockVault();
    router.replace("/");
  }, [lockVault, router]);

  const savePreferences = useCallback(
    async (prefs) => {
      if (!token) {
        throw new ApiError("Sign in to save preferences to your account.", 401, false);
      }
      const updated = await updateUserPreferences(token, prefs);
      setUser(updated);
      if (updated?.preferred_mode) {
        setAtmosphereModeState(updated.preferred_mode);
        writeSessionValue(SESSION_MODE_KEY, updated.preferred_mode);
      }
      return updated;
    },
    [token]
  );

  const value = useMemo(
    () => ({
      token,
      user,
      isAuthenticated: Boolean(token && user),
      authLoading,
      isOffline: isOffline || !backendReachable,
      browserOffline: isOffline,
      backendReachable,
      reduceMotion,
      textReadability,
      colorTheme,
      atmosphereMode,
      selectedProvider,
      onboarded,
      helpOpen,
      setHelpOpen,
      setReduceMotion,
      setTextReadability,
      setColorTheme,
      toggleColorTheme,
      setAtmosphereMode,
      setSelectedProvider,
      setOnboarded,
      login,
      register,
      logout,
      savePreferences,
      refreshHealth,
      hasVaultBundle: Boolean(vaultBundle),
      vaultUnlocked: Boolean(vaultUnlockedState),
      vaultUnlockedState,
      setupVault,
      unlockVault,
      recoverVault,
      lockVault,
      registerItemKeyInKeyring,
      cryptoDestroyItemKey,
      cryptoDestroyMasterVault,
    }),
    [
      token,
      user,
      authLoading,
      isOffline,
      backendReachable,
      reduceMotion,
      textReadability,
      colorTheme,
      atmosphereMode,
      selectedProvider,
      onboarded,
      helpOpen,
      setReduceMotion,
      setTextReadability,
      setColorTheme,
      toggleColorTheme,
      setAtmosphereMode,
      setSelectedProvider,
      setOnboarded,
      login,
      register,
      logout,
      savePreferences,
      refreshHealth,
      vaultBundle,
      vaultUnlockedState,
      setupVault,
      unlockVault,
      recoverVault,
      lockVault,
      registerItemKeyInKeyring,
      cryptoDestroyItemKey,
      cryptoDestroyMasterVault,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

export function useOptionalAuth() {
  return useContext(AuthContext);
}
