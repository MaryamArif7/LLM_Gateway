"use client";
import React, { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getStoredKey } from "@/lib/api";

// Sends signed-out visitors to the login page. This only decides what to show,
// the backend is what actually refuses requests without a valid credential.
export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!getStoredKey()) {
      router.replace(`/login?next=${encodeURIComponent(pathname || "/dashboard/chat")}`);
      return;
    }
    setReady(true);
  }, [router, pathname]);

  if (!ready) return null;
  return <>{children}</>;
}
