import React, { useState, useEffect, useRef, createContext, useContext } from 'react';
import type { ReactNode } from 'react';
import { UiPath } from '@uipath/uipath-typescript/core';

interface AuthContextType {
  isAuthenticated: boolean;
  isLoading: boolean;
  sdk: UiPath;
  login: () => Promise<void>;
  logout: () => void;
  error: string | null;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // `new UiPath()` reads clientId/orgName/tenantName/baseUrl/scope/redirectUri
  // from <meta name="uipath:*"> tags. The uipathCodedApps() Vite plugin
  // injects them locally from uipath.json; the platform injects them in prod.
  const [sdk] = useState<UiPath>(() => new UiPath());
  const didInit = useRef(false);

  // Returns at once when a token is already stored; otherwise redirects to
  // UiPath, which comes straight back without a prompt when the user is
  // already signed in there. While the browser is leaving, stay on the
  // loading screen instead of flashing the signed-out screen.
  const signIn = async () => {
    await sdk.initialize();
    if (sdk.isAuthenticated()) {
      setIsAuthenticated(true);
      setIsLoading(false);
    }
  };

  useEffect(() => {
    // Guard against React Strict Mode's double-invocation in dev.
    // OAuth authorization codes are single-use — calling completeOAuth()
    // twice would fail the second time with "Authentication failed".
    if (didInit.current) return;
    didInit.current = true;

    const initializeAuth = async () => {
      try {
        // UiPath redirects back with ?error= (e.g. invalid_scope,
        // access_denied) instead of ?code= when it refuses the sign-in. The
        // SDK only looks for code, so auto sign-in would redirect again and
        // loop — surface it instead.
        const params = new URLSearchParams(window.location.search);
        const oauthError = params.get('error');
        if (oauthError) {
          window.history.replaceState({}, document.title, window.location.pathname);
          throw new Error(params.get('error_description') || oauthError);
        }
        if (sdk.isInOAuthCallback()) {
          let completed = false;
          try {
            completed = await sdk.completeOAuth();
          } finally {
            // Strip OAuth params even when the exchange fails — a leftover
            // single-use code makes every refresh or retry reuse it and fail.
            window.history.replaceState({}, document.title, window.location.pathname);
          }
          // A failed callback must surface, not re-redirect — redirecting
          // again on failure loops the browser between the app and UiPath.
          if (!completed || !sdk.isAuthenticated()) {
            throw new Error('Sign-in did not complete');
          }
        }
        await signIn();
      } catch (err) {
        console.error('Authentication failed:', err);
        // Drop the half-finished sign-in (stale PKCE state survives a failed
        // exchange) so the retry button starts a fresh flow.
        sdk.logout();
        setError(err instanceof Error ? err.message : 'Authentication failed');
        setIsLoading(false);
      }
    };
    initializeAuth();
  }, [sdk]);

  const login = async () => {
    setIsLoading(true);
    setError(null);
    try {
      await signIn();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
      setIsLoading(false);
    }
  };

  const logout = () => {
    sdk.logout();
    setIsAuthenticated(false);
    setError(null);
  };

  return (
    <AuthContext.Provider value={{ isAuthenticated, isLoading, sdk, login, logout, error }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
