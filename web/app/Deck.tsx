"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { wrapIndex, loopOffset, tapePose, nearestTarget } from "../lib/deck.mjs";
import { yearOf } from "../lib/meeting.mjs";
import { springStep } from "../lib/spring.mjs";

interface Meeting {
  meeting_id: string;
  condition: string;
  date: string;
}

interface DeckProps {
  meetings: Meeting[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  spinTo?: string | null;
  playingId?: string | null;
}

interface TapeItem {
  id: string | null;
  label: string;
  condition: string;
  year: string;
  count?: number;
}

export default function Deck({ meetings, selectedId, onSelect, spinTo, playingId }: DeckProps) {
  // Build tape list: "All meetings" first, then one per meeting
  const tapes: TapeItem[] = [
    { id: null, label: "ALL MEETINGS", condition: "ALL MEETINGS", year: "", count: meetings.length },
    ...meetings.map((m) => ({
      id: m.meeting_id,
      label: m.condition.toUpperCase(),
      condition: m.condition,
      year: yearOf(m.date),
    })),
  ];
  const n = tapes.length;

  // Index of the currently selected tape
  const selectedIndex = selectedId === null ? 0 : Math.max(0, tapes.findIndex((t) => t.id === selectedId));

  const [target, setTarget] = useState(selectedIndex);
  const [centre, setCentre] = useState(selectedIndex);
  const centreRef = useRef(selectedIndex);
  const velRef = useRef(0);
  const animRef = useRef<number | null>(null);
  const lastTimeRef = useRef<number | null>(null);
  const liveAnnounceRef = useRef<HTMLDivElement>(null);
  const probeRef = useRef<HTMLDivElement>(null);
  const listboxRef = useRef<HTMLDivElement>(null);
  const [spacing, setSpacing] = useState(200);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [narrow, setNarrow] = useState(false);

  // Detect prefers-reduced-motion
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  // Detect narrow viewport
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 700px)");
    setNarrow(mq.matches);
    const handler = (e: MediaQueryListEvent) => setNarrow(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  // Measure spacing from probe element
  const measureSpacing = useCallback(() => {
    if (probeRef.current) {
      setSpacing(probeRef.current.offsetWidth || 200);
    }
  }, []);

  useEffect(() => {
    measureSpacing();
    window.addEventListener("resize", measureSpacing);
    return () => window.removeEventListener("resize", measureSpacing);
  }, [measureSpacing]);

  // Spring animation loop
  useEffect(() => {
    if (animRef.current !== null) {
      cancelAnimationFrame(animRef.current);
      animRef.current = null;
    }

    if (reducedMotion) {
      centreRef.current = target;
      setCentre(target);
      velRef.current = 0;
      return;
    }

    const step = (ts: number) => {
      const dt = lastTimeRef.current === null ? 1 / 60 : (ts - lastTimeRef.current) / 1000;
      lastTimeRef.current = ts;

      const [nx, nv] = springStep(centreRef.current, velRef.current, target, dt);
      velRef.current = nv;
      centreRef.current = nx;
      setCentre(nx);

      if (Math.abs(nx - target) > 0.001 || Math.abs(nv) > 0.001) {
        animRef.current = requestAnimationFrame(step);
      } else {
        centreRef.current = target;
        setCentre(target);
        velRef.current = 0;
        animRef.current = null;
        lastTimeRef.current = null;
      }
    };

    animRef.current = requestAnimationFrame(step);
    return () => {
      if (animRef.current !== null) {
        cancelAnimationFrame(animRef.current);
        animRef.current = null;
        lastTimeRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, reducedMotion]);

  // spinTo: when spinTo changes to a meeting id, move target to that tape without calling onSelect.
  // n is included so the effect reruns when meetings arrive after the clip load.
  useEffect(() => {
    if (!spinTo) return;
    const idx = tapes.findIndex((t) => t.id === spinTo);
    if (idx !== -1) {
      setTarget((prev) => nearestTarget(prev, idx, n));
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spinTo, n]);

  // Live region announcement on target change
  useEffect(() => {
    if (!liveAnnounceRef.current) return;
    const tape = tapes[wrapIndex(target, n)];
    if (!tape) return;
    const text = tape.id === null
      ? "All meetings"
      : tape.year
        ? tape.condition + ", " + tape.year
        : tape.condition;
    liveAnnounceRef.current.textContent = text;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target]);

  // Wheel handler (passive: false to allow preventDefault)
  const wheelCooldownRef = useRef(false);
  useEffect(() => {
    const el = listboxRef.current;
    if (!el) return;
    const handler = (e: WheelEvent) => {
      e.preventDefault();
      if (wheelCooldownRef.current) return;
      wheelCooldownRef.current = true;
      setTimeout(() => { wheelCooldownRef.current = false; }, 120);
      const dir = e.deltaY > 0 ? 1 : -1;
      setTarget((prev) => prev + dir);
    };
    el.addEventListener("wheel", handler, { passive: false });
    return () => el.removeEventListener("wheel", handler);
  }, [n]);

  // Keyboard handler
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setTarget((prev) => prev - 1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setTarget((prev) => prev + 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      setTarget((prev) => nearestTarget(prev, 0, n));
    } else if (e.key === "End") {
      e.preventDefault();
      setTarget((prev) => nearestTarget(prev, n - 1, n));
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      const tape = tapes[wrapIndex(target, n)];
      if (tape) onSelect(tape.id);
    }
  };

  const centredIndex = wrapIndex(Math.round(centre), n);
  const centredTapeId = `deck-tape-${centredIndex}`;
  const headingId = "deck-heading";

  return (
    <div className="deck-wrapper">
      <div
        ref={probeRef}
        className="deck-spacing-probe"
        aria-hidden="true"
        style={{ width: "max(150px, calc(260 * var(--u)))", position: "absolute", visibility: "hidden", pointerEvents: "none" }}
      />
      <p id={headingId} className="deck-heading">Condition</p>
      <div
        ref={listboxRef}
        role="listbox"
        aria-orientation="horizontal"
        aria-labelledby={headingId}
        aria-activedescendant={centredTapeId}
        tabIndex={0}
        className="deck-track"
        onKeyDown={handleKeyDown}
      >
        {tapes.map((tape, i) => {
          const rawOffset = loopOffset(i, centre, n);
          const visibleCutoff = narrow ? 1 : 3;
          const offset = rawOffset * spacing;
          const pose = tapePose(offset, spacing);
          const isHidden = pose.hidden || Math.abs(rawOffset) > visibleCutoff;
          const isSelected = tape.id === selectedId || (tape.id === null && selectedId === null);
          const isPlaying = tape.id !== null && tape.id === playingId;
          const liftPx = isPlaying ? `calc(${pose.drop}px - calc(24 * var(--u)))` : `${pose.drop}px`;
          const ariaLabel = tape.id === null
            ? `All meetings, ${tape.count} meetings`
            : tape.year ? `${tape.condition}, ${tape.year}` : tape.condition;
          return (
            <div
              key={tape.id ?? "all"}
              id={i === centredIndex ? centredTapeId : `deck-tape-${i}`}
              role="option"
              aria-selected={isSelected}
              aria-label={ariaLabel}
              className={"deck-tape" + (isSelected ? " deck-tape--selected" : "") + (isPlaying ? " deck-tape--playing" : "")}
              style={{
                transform: `translate(${pose.x}px, ${liftPx}) rotate(${pose.rotate * 0.5}rad)`,
                visibility: isHidden ? "hidden" : "visible",
              }}
              onClick={() => {
                setTarget((prev) => nearestTarget(prev, i, n));
                onSelect(tape.id);
              }}
            >
              <div className="deck-tape-body">
                <div className="deck-tape-reel deck-tape-reel--left" aria-hidden="true" />
                <div className="deck-tape-reel deck-tape-reel--right" aria-hidden="true" />
                <div className="deck-tape-label" aria-hidden="true">
                  <span className="deck-tape-condition">
                    {tape.id === null
                      ? <>ALL MEETINGS<br /><span className="deck-tape-count">{tape.count} meetings</span></>
                      : tape.label}
                  </span>
                  {tape.year && <span className="deck-tape-year">{tape.year}</span>}
                  {isPlaying && <span className="deck-tape-playing-badge">PLAYING</span>}
                  {!isPlaying && isSelected && <span className="deck-tape-selected-badge">SELECTED</span>}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <div
        ref={liveAnnounceRef}
        aria-live="polite"
        className="sr-only"
      />
    </div>
  );
}
