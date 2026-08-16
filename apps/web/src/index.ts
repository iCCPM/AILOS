/**
 * Interface layer placeholder.
 * Must not import domain internals (T-W1).
 */
export const APP_NAME = "AILOS";

export function health(): { status: "ok"; app: string } {
  return { status: "ok", app: APP_NAME };
}
