"use client";
import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { changePassword, getMe, logout, type AuthUser } from "@/lib/api";

export default function AccountPage() {
  const router = useRouter();
  const [me, setMe] = useState<AuthUser | null>(null);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    getMe().then(setMe).catch((e) => setError(e.message));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setDone(false);
    if (next.length < 8) {
      setError("Use at least 8 characters for the new password.");
      return;
    }
    setLoading(true);
    try {
      await changePassword(me?.has_password ? current : null, next);
      setMe(await getMe());
      setCurrent("");
      setNext("");
      setDone(true);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleSignOut() {
    logout();
    router.replace("/login");
  }

  const input =
    "rounded-xl border border-border bg-card px-4 py-2.5 text-sm outline-none focus:border-primary/50";

  return (
    <div className="mx-auto max-w-md px-5 py-10 text-foreground">
      <h1 className="text-2xl font-semibold">Account</h1>
      <p className="mt-1 text-sm text-muted-foreground">{me ? me.email : "Loading..."}</p>

      <form onSubmit={handleSubmit} className="mt-8 flex flex-col gap-3">
        <h2 className="text-sm font-medium">{me && !me.has_password ? "Set a password" : "Change password"}</h2>
        {me && !me.has_password && (
          <p className="text-xs text-muted-foreground">
            This account was made before logins existed. Set a password to sign in with your email.
          </p>
        )}
        {me?.has_password && (
          <input
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            placeholder="Current password"
            className={input}
          />
        )}
        <input
          type="password"
          autoComplete="new-password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          placeholder="New password (8 characters or more)"
          className={input}
        />
        {error && <p className="text-sm text-destructive">{error}</p>}
        {done && <p className="text-sm text-muted-foreground">Password saved. Other devices were signed out.</p>}
        <button
          type="submit"
          disabled={loading || !next || (!!me?.has_password && !current)}
          className="rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
        >
          {loading ? "Saving..." : "Save password"}
        </button>
      </form>

      <button onClick={handleSignOut} className="mt-8 text-sm text-muted-foreground underline">
        Sign out
      </button>
    </div>
  );
}
