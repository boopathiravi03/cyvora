import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useAuth } from "@/hooks/useAuth";
import { api } from "@/services/api";

interface Preferences {
  theme: string;
  highlightPhrases: boolean;
  expandPhraseDetails: boolean;
}

interface PreferencesContextValue extends Preferences {
  isSaving: boolean;
  setHighlightPhrases: (value: boolean) => Promise<void>;
  setExpandPhraseDetails: (value: boolean) => Promise<void>;
  setTheme: (theme: string) => Promise<void>;
  refreshPreferences: () => Promise<void>;
}

const DEFAULTS: Preferences = {
  theme: "obsidian",
  highlightPhrases: true,
  expandPhraseDetails: true,
};

const PreferencesContext = createContext<PreferencesContextValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [prefs, setPrefs] = useState<Preferences>(DEFAULTS);
  const [isSaving, setIsSaving] = useState(false);

  const refreshPreferences = useCallback(async () => {
    if (!isAuthenticated) {
      setPrefs(DEFAULTS);
      return;
    }
    try {
      const data = await api.getSettings();
      setPrefs({
        theme: data.preferences.theme,
        highlightPhrases: data.preferences.highlight_enabled,
        expandPhraseDetails: data.preferences.show_explanations,
      });
    } catch {
      // Keep current values if unreachable
    }
  }, [isAuthenticated]);

  useEffect(() => {
    void refreshPreferences();
  }, [refreshPreferences]);

  const persistUpdate = async (patch: {
    theme?: string;
    highlight_enabled?: boolean;
    show_explanations?: boolean;
  }) => {
    if (!isAuthenticated) return;
    setIsSaving(true);
    try {
      const updated = await api.updateSettings(patch);
      setPrefs({
        theme: updated.preferences.theme,
        highlightPhrases: updated.preferences.highlight_enabled,
        expandPhraseDetails: updated.preferences.show_explanations,
      });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <PreferencesContext.Provider
      value={{
        ...prefs,
        isSaving,
        setHighlightPhrases: (highlightPhrases) =>
          persistUpdate({ highlight_enabled: highlightPhrases }),
        setExpandPhraseDetails: (expandPhraseDetails) =>
          persistUpdate({ show_explanations: expandPhraseDetails }),
        setTheme: (theme) => persistUpdate({ theme }),
        refreshPreferences,
      }}
    >
      {children}
    </PreferencesContext.Provider>
  );
}

export function usePreferences() {
  const ctx = useContext(PreferencesContext);
  if (!ctx) {
    throw new Error("usePreferences must be used inside PreferencesProvider");
  }
  return ctx;
}
