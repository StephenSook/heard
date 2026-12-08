"use client";

import { useEffect, useRef, useState } from "react";
import { chase, targetOf } from "../lib/progress.mjs";

interface LoaderProps {
  done: number;
  total: number;
  onDone: () => void;
}

export default function Loader({ done, total, onDone }: LoaderProps) {
  const target = targetOf(done, total);
  const ready = done === total;

  const [shown, setShown] = useState(0);
  const [fading, setFading] = useState(false);
  const [showSkip, setShowSkip] = useState(false);
  const [srText, setSrText] = useState("Loading Heard");

  const shownRef = useRef(shown);
  const readyRef = useRef(ready);
  // forcedRef is set only by the 15 s timer and is never reset by renders
  const forcedRef = useRef(false);
  const doneFiredRef = useRef(false);
  const rafRef = useRef<number | null>(null);
  const lastTimeRef = useRef<number | null>(null);
  const skipTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const forceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Keep readyRef in sync with props (but NOT forcedRef)
  shownRef.current = shown;
  readyRef.current = ready;

  // Detect reduced-motion preference
  const prefersReducedMotion =
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Helper: fire onDone at most once
  function fireDone() {
    if (doneFiredRef.current) return;
    doneFiredRef.current = true;
    setSrText("Loaded");
    onDone();
  }

  // Skip-button timer (3 s) and force-ready timer (15 s)
  useEffect(() => {
    skipTimerRef.current = setTimeout(() => setShowSkip(true), 3000);
    forceTimerRef.current = setTimeout(() => {
      forcedRef.current = true;
    }, 15000);
    return () => {
      if (skipTimerRef.current) clearTimeout(skipTimerRef.current);
      if (forceTimerRef.current) clearTimeout(forceTimerRef.current);
    };
  }, []);

  // rAF chase loop
  useEffect(() => {
    if (prefersReducedMotion) {
      setShown(Math.round(target));
      if (readyRef.current || forcedRef.current) {
        fireDone();
      }
      return;
    }

    function frame(ts: number) {
      const dt = lastTimeRef.current === null ? 0 : (ts - lastTimeRef.current) / 1000;
      lastTimeRef.current = ts;
      const isReady = readyRef.current || forcedRef.current;
      const next = chase(shownRef.current, targetOf(done, total), dt, isReady);
      setShown(next);
      shownRef.current = next;
      if (next < 100) {
        rafRef.current = requestAnimationFrame(frame);
      } else {
        // Count reached 100: wait 350 ms then fade
        setTimeout(() => {
          setSrText("Loaded");
          setFading(true);
          setTimeout(() => fireDone(), 500);
        }, 350);
      }
    }

    rafRef.current = requestAnimationFrame(frame);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [done, total]);

  const displayCount = Math.round(shown);
  // 10 ticks: tick i fills when shown >= (i+1)*10
  const ticks = Array.from({ length: 10 }, (_, i) => shown >= (i + 1) * 10);

  function handleSkip() {
    fireDone();
  }

  return (
    <div
      className="loader-overlay"
      style={{
        position: "fixed",
        inset: 0,
        background: "var(--surround)",
        zIndex: 9999,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "1.5rem",
        opacity: fading ? 0 : 1,
        transition: fading ? "opacity 0.5s linear" : "none",
      }}
    >
      {/* Screen-reader status -- announced once per state change */}
      <span role="status" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)", whiteSpace: "nowrap" }}>
        {srText}
      </span>

      {/* Visual content -- aria-hidden */}
      <div aria-hidden="true" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" }}>
        <span
          style={{
            fontFamily: "var(--font-mono), monospace",
            fontWeight: 500,
            letterSpacing: "-0.03em",
            textTransform: "uppercase",
            color: "var(--text-secondary)",
            fontSize: "clamp(14px, 2vw, 24px)",
          }}
        >
          LOADING
        </span>

        <span
          style={{
            fontFamily: "var(--font-pixel), monospace",
            fontVariantNumeric: "tabular-nums",
            fontSize: "clamp(32px, 6vw, 80px)",
            color: "var(--text-primary)",
            lineHeight: 1,
          }}
        >
          {displayCount}%
        </span>

        {/* Tick bar: dashed track with 10 ticks */}
        <div
          style={{
            display: "flex",
            gap: "4px",
            alignItems: "center",
          }}
        >
          {ticks.map((filled, i) => (
            <div
              key={i}
              style={{
                width: "clamp(16px, 3vw, 32px)",
                height: "clamp(6px, 1vw, 10px)",
                borderRadius: "2px",
                border: "1px dashed var(--text-tertiary)",
                background: filled ? "var(--text-accent)" : "transparent",
                transition: "background 0.1s",
              }}
            />
          ))}
        </div>
      </div>

      {showSkip && (
        <button
          type="button"
          onClick={handleSkip}
          style={{ marginTop: "0.5rem" }}
        >
          Skip
        </button>
      )}
    </div>
  );
}
