/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  /** Défini (« 1 ») pour l'application de bureau (desktop/build.ps1). */
  readonly VITE_DESKTOP?: string;
  readonly VITE_SITE_URL?: string;
}
