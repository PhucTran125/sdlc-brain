export type Screen = "login" | "password";

export function nextScreen(status: number, code: string | undefined): Screen | null {
  if (status === 401) return "login";
  if (status === 403 && code === "password_change_required") return "password";
  return null;
}

export function safeReturn(path: string | null): string | null {
  return path && /^\/(?![/\\])/.test(path) ? path : null;
}

type Listener = (screen: Screen) => void;
const listeners = new Set<Listener>();

export function onSessionProblem(listener: Listener): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function reportSession(status: number, code: string | undefined): void {
  const screen = nextScreen(status, code);
  if (screen) listeners.forEach((listener) => listener(screen));
}
