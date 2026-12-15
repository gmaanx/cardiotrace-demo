import { useCallback, useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { easeInk } from "./easing";

export type ResolvedTheme = "light" | "dark";

export interface ThemeToggleOrigin {
  x: number;
  y: number;
}

interface ViewTransitionLike {
  ready: Promise<void>;
  finished: Promise<void>;
  skipTransition?: () => void;
}

type DocumentWithVT = Document & {
  startViewTransition?: (cb: () => void) => ViewTransitionLike;
};

let activeTransition: ViewTransitionLike | null = null;

function readInitialTheme(): ResolvedTheme {
  try {
    const saved = window.localStorage.getItem("cardiotrace-theme");
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    return "dark";
  }
  // Default to Lumin Dark theme (respects system light if explicitly preferred)
  if (typeof window !== "undefined" && window.matchMedia) {
    return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  return "dark";
}

function applyThemeToDom(resolved: ResolvedTheme): void {
  document.documentElement.dataset.theme = resolved;
  const themeMeta = document.querySelector('meta[name="theme-color"]');
  if (themeMeta) {
    themeMeta.setAttribute("content", resolved === "dark" ? "#0D100F" : "#F2F3F1");
  }
}

function buildInkBloomKeyframes(ox: number, oy: number): string[] {
  const w = window.innerWidth;
  const h = window.innerHeight;
  const maxDist = Math.max(
    Math.hypot(ox, oy),
    Math.hypot(w - ox, oy),
    Math.hypot(ox, h - oy),
    Math.hypot(w - ox, h - oy),
  );
  const frames: string[] = [];
  const count = 24;
  for (let i = 0; i < count; i += 1) {
    const p = easeInk(i / (count - 1));
    const r = Math.max(0, p * (maxDist + 40));
    frames.push(`circle(${r.toFixed(1)}px at ${ox.toFixed(1)}px ${oy.toFixed(1)}px)`);
  }
  return frames;
}

export function useThemeMode(): {
  theme: ResolvedTheme;
  toggleTheme: (origin?: ThemeToggleOrigin) => void;
} {
  const [theme, setTheme] = useState<ResolvedTheme>(readInitialTheme);

  useEffect(() => {
    applyThemeToDom(theme);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onSysChange = () => {
      try {
        const saved = window.localStorage.getItem("cardiotrace-theme");
        if (saved === "light" || saved === "dark") return;
      } catch {
        return;
      }
      const next: ResolvedTheme = mq.matches ? "dark" : "light";
      setTheme(next);
      applyThemeToDom(next);
    };
    mq.addEventListener("change", onSysChange);
    return () => mq.removeEventListener("change", onSysChange);
  }, [theme]);

  const toggleTheme = useCallback((origin?: ThemeToggleOrigin) => {
    const current: ResolvedTheme =
      document.documentElement.dataset.theme === "light" ? "light" : "dark";
    const target: ResolvedTheme = current === "dark" ? "light" : "dark";

    const commit = () => {
      try {
        window.localStorage.setItem("cardiotrace-theme", target);
      } catch {
        // Ignore storage restrictions
      }
      applyThemeToDom(target);
      flushSync(() => setTheme(target));
    };

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const docVT = document as DocumentWithVT;
    if (reducedMotion || typeof docVT.startViewTransition !== "function") {
      commit();
      return;
    }

    if (activeTransition?.skipTransition) {
      activeTransition.skipTransition();
      activeTransition = null;
    }

    const pt = origin ?? { x: window.innerWidth - 48, y: 32 };
    const root = document.documentElement;
    root.classList.add("theme-bloom-vt");

    const vt = docVT.startViewTransition(() => commit());
    activeTransition = vt;

    vt.ready
      .then(() => {
        const frames = buildInkBloomKeyframes(pt.x, pt.y);
        root.animate(
          { clipPath: frames },
          {
            duration: 520,
            easing: "linear",
            pseudoElement: "::view-transition-new(root)",
            fill: "forwards",
          },
        );
      })
      .catch(() => root.classList.remove("theme-bloom-vt"));

    vt.finished
      .finally(() => {
        if (activeTransition === vt) {
          activeTransition = null;
          root.classList.remove("theme-bloom-vt");
        }
      })
      .catch(() => undefined);
  }, []);

  return { theme, toggleTheme };
}
