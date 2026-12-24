/** A small stand-in for next/navigation that keeps the address in jsdom's window.location. */
import { useSyncExternalStore } from "react";
import { vi } from "vitest";

const listeners = new Set<() => void>();
export function goTo(url: string) {
  window.history.replaceState(null, "", url);
  listeners.forEach((fn) => fn());
}
const use = (read: () => string) =>
  useSyncExternalStore((fn) => (listeners.add(fn), () => void listeners.delete(fn)), read, read);

export const router = { replace: vi.fn(goTo), push: vi.fn(goTo), prefetch: vi.fn() };
export const usePathname = () => use(() => window.location.pathname);
export const useSearchParams = () => new URLSearchParams(use(() => window.location.search));
export const useRouter = () => router;
export const useParams = () => ({ id: window.location.pathname.split("/")[2] });
