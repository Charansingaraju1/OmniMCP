import React, { useState } from "react";
import { api, ApiError, setAuthToken, type AuthUser } from "../../lib/api";
import { RelayVaultLogo } from "../common/RelayVaultLogo";
import { RelayNetCanvas } from "../common/RelayNetCanvas";
import { Button, Card, Input } from "../ui/primitives";

export function AuthGate({ onAuthenticated }: { onAuthenticated: (user: AuthUser) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res =
        mode === "register"
          ? await api.register({ email, password, display_name: displayName })
          : await api.login({ email, password });
      setAuthToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[var(--bg)] p-6 text-[var(--text)]">
      <RelayNetCanvas opacity={0.65} />
      <Card className="relative z-10 w-full max-w-md p-6 space-y-5 backdrop-blur-sm bg-[var(--surface)]/92">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-[10px] bg-[var(--accent-soft)]">
            <RelayVaultLogo className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-[18px] font-semibold tracking-[-0.015em]">OmniMCP</h1>
            <p className="text-[12px] text-[var(--text-muted)]">Everything connected. One gateway.</p>
          </div>
        </div>

        <div className="grid grid-cols-2 rounded-[8px] border border-[var(--border)] bg-[var(--bg-secondary)] p-0.5 text-[12px]">
          <button
            type="button"
            onClick={() => { setMode("login"); setError(null); }}
            className={`rounded-[6px] py-1.5 font-medium cursor-pointer ${mode === "login" ? "bg-[var(--surface)] text-[var(--text)]" : "text-[var(--text-muted)]"}`}
          >
            Sign in
          </button>
          <button
            type="button"
            onClick={() => { setMode("register"); setError(null); }}
            className={`rounded-[6px] py-1.5 font-medium cursor-pointer ${mode === "register" ? "bg-[var(--surface)] text-[var(--text)]" : "text-[var(--text-muted)]"}`}
          >
            Create account
          </button>
        </div>

        {error && (
          <div className="rounded-[8px] border border-[var(--danger-dot)] bg-[var(--danger-bg)] px-3 py-2 text-[12px] text-[var(--danger)]">
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
          {mode === "register" && (
            <div className="space-y-1">
              <label className="text-[12px] font-medium">Display name</label>
              <Input
                placeholder="Your name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
          )}
          <div className="space-y-1">
            <label className="text-[12px] font-medium">Email</label>
            <Input
              type="email"
              required
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <label className="text-[12px] font-medium">Password</label>
            <Input
              type="password"
              required
              minLength={8}
              placeholder="At least 8 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <Button type="submit" variant="primary" className="w-full" disabled={busy}>
            {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create OmniMCP Account"}
          </Button>
        </form>

        <p className="text-[11px] leading-4 text-[var(--text-muted)]">
          Each account has isolated workspaces, connections, logs, and Fernet-encrypted credentials stored on the server.
        </p>
      </Card>
    </div>
  );
}
