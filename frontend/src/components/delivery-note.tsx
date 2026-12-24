"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";

/** Says so when messages do not really leave (backend MESSAGE_TRANSPORT). */
export function DeliveryNote({ mode }: { mode: string }) {
  const { tr } = useAuth();
  if (mode !== "simulate" && mode !== "off") return null;
  return (
    <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-sm text-warning khmer-safe">
      {tr(mode === "simulate" ? "Practice mode: messages are recorded as sent, but none leaves this computer." : "No message service is connected yet, so messages wait.")}
    </p>
  );
}
