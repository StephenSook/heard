"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { printCard } from "../lib/printcard.mjs";
import { activeWordIndex, mergeNotice } from "../lib/highlight.mjs";
import { quoteIsFull } from "../lib/quote.mjs";
import { STORAGE_KEY, reduceEffectsFrom } from "../lib/effects.mjs";
import { makeLatest } from "../lib/latest.mjs";
import { formatTimecode } from "../lib/timecode.mjs";
import { watchUrlAt } from "../lib/youtube.mjs";
import { meetingIdOf, yearOf } from "../lib/meeting.mjs";
import { prefillFrom } from "../lib/prefill.mjs";
import { CHANNEL_FRAMES } from "../lib/channel.mjs";
import { scrollTopFor } from "../lib/wordwindow.mjs";
import { hrefForLine } from "../lib/cardlinks.mjs";
import { UNAVAILABLE_CARD } from "../lib/offline_card.mjs";
import { cardHeading } from "../lib/outage.mjs";
import { formatLength, reportLink } from "../lib/backlabel.mjs";
import { shareUrl, isClipId } from "../lib/share.mjs";
import { micSupported, dictationText } from "../lib/asr.mjs";
import { EXAMPLES } from "../lib/examples.mjs";
import { nextMeetingButtons, nextMeetingRequest, searchAllShown } from "../lib/nextmeetings.mjs";
import {
  ASR_LOAD_LIMIT_MS,
  ASR_SLOW_NOTE,
  YT_SCRIPT_LIMIT_MS,
  askDisabled,
  cancellable,
  copyShareLink,
  makeScriptLoader,
  resetYtBootstrap,
  startupOverlayShown,
  ytApiReady,
  ytScriptUrl,
} from "../lib/recover.mjs";
import {
  ASK_DEADLINE_MS,
  CLIP_DEADLINE_MS,
  MEETINGS_DEADLINE_MS,
  fetchJsonWithDeadline,
  retryAction,
  meetingListFrom,
  isAnswer,
  isDeadline,
  withDeadline,
} from "../lib/deadline.mjs";
import Loader from "./Loader";
import Deck from "./Deck";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface Meeting {
  meeting_id: string;
  condition: string;
  date: string;
  video_seconds?: number | null;
  report_url?: string | null;
  report_source?: string | null;
}

interface Archive {
  meetings: number;
  hours: number;
  passages: number;
}

interface Notice {
  lines: string[];
  links: string[];
}

interface ClipData {
  id: string;
  video_id: string;
  start_second: number;
  end_second: number;
  words: string[];
  word_times: (number | null)[];
  interpolated: boolean;
}

type AskResponse =
  | { status: "invalid"; reason?: string }
  // next_meetings is read only through nextMeetingButtons, which skips bad entries.
  | { status: "silent"; message: string; notice?: Notice; next_meetings?: unknown }
  | { status: "resting"; message: string; notice: Notice | null }
  | { status: "card"; card: { label: string; play: false; lines: string[]; links: string[] } }
  | {
      status: "play";
      clip: ClipData;
      label: string;
      source_url: string;
      notice: Notice | null;
    };

interface AskRequest {
  question: string;
  meeting_id: string | null;
  not_now: boolean;
  ack_label?: string;
}

// What "Try again" under the outage card redoes (see retryAction).
type RetryTarget = { kind: "ask"; request: AskRequest } | { kind: "clip"; id: string };

// A fresh object every time: focus and scroll effects compare results by identity,
// so a second outage after a retry must still move focus to the card.
function offlineResult(): AskResponse {
  return {
    status: "card",
    card: UNAVAILABLE_CARD as { label: string; play: false; lines: string[]; links: string[] },
  };
}

// ---------------------------------------------------------------------------
// YT IFrame API global types
// ---------------------------------------------------------------------------

declare global {
  interface Window {
    GraniteEngine: {
      init(opts: { onProgress?: (p: { loaded: number; total: number; pct: number; cached?: boolean }) => void }): Promise<unknown>;
      startDictation(opts: {
        stream: MediaStream;
        onTranscript: (s: { committed: string; tentative: string }) => void;
        onError: (err: unknown) => void;
      }): Promise<{ stop(): Promise<void> }>;
    };
    YT: {
      Player: new (
        el: HTMLElement,
        opts: {
          width: number;
          height: number;
          host?: string;
          playerVars?: Record<string, number | string>;
          events?: {
            onReady?: (e: { target: YTPlayer }) => void;
            onError?: (e: { data: number }) => void;
            onStateChange?: (e: { data: number }) => void;
          };
        }
      ) => YTPlayer;
      ready?: (fn: () => void) => void;
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

interface YTPlayer {
  loadVideoById(opts: {
    videoId: string;
    startSeconds: number;
    endSeconds: number;
  }): void;
  getCurrentTime(): number;
  playVideo(): void;
  getPlayerState(): number;
  destroy(): void;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

// The YouTube IFrame API script. If the script tag fails to load, or the API
// is not ready within YT_SCRIPT_LIMIT_MS (iframe_api itself, or the
// www-widgetapi.js it inserts, hangs or fails), the loader removes the tag,
// undoes the half-finished bootstrap and resets; the waiting player shows the
// quote-and-link fallback, and the next answer starts a fresh load.
let ytReadyHookSet = false;
const ytLoader = makeScriptLoader(
  (fail, attempt) => {
    if (!ytReadyHookSet) {
      ytReadyHookSet = true;
      const prev = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        if (prev) prev();
        // Count it only when a player can actually be made.
        if (ytApiReady(window)) ytLoader.ready();
      };
    }
    // A widget script that finished late may have made the API usable already.
    if (ytApiReady(window)) {
      ytLoader.ready();
      return;
    }
    const script = document.createElement("script");
    // A retry gets a fresh URL, so it cannot join a request that is still hanging.
    script.src = ytScriptUrl(attempt);
    script.onerror = () => {
      fail(new Error("The YouTube player script did not load."));
    };
    document.head.appendChild(script);
    return () => {
      script.remove();
      resetYtBootstrap(window, document);
    };
  },
  { timeoutMs: YT_SCRIPT_LIMIT_MS }
);

function loadYTApi(): Promise<void> {
  return ytLoader.load();
}

function NoticeView({ notice }: { notice: Notice }) {
  // Help lines stay links, the same way the safety card renders them.
  const hrefs = notice.lines.map((line) => hrefForLine(line, notice.links));
  const used = new Set(hrefs.filter(Boolean));
  return (
    <div>
      {notice.lines.map((line, i) => {
        const href = hrefs[i];
        return href ? (
          <p key={i}>
            <a href={href}>{line}</a>
          </p>
        ) : (
          <p key={i}>{line}</p>
        );
      })}
      {notice.links
        .filter((link) => !used.has(link))
        .map((link, i) => (
          <p key={i}>
            <a href={link}>{link}</a>
          </p>
        ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// YouTube player component
// ---------------------------------------------------------------------------

interface PlayerProps {
  clip: ClipData;
  onPlayerReady: (player: YTPlayer) => void;
  onFail: () => void;
  onState: (state: number) => void;
}

function YouTubePlayer({ clip, onPlayerReady, onFail, onState }: PlayerProps) {
  const divRef = useRef<HTMLDivElement>(null);
  const onFailRef = useRef(onFail);
  const onStateRef = useRef(onState);
  onFailRef.current = onFail;
  onStateRef.current = onState;

  useEffect(() => {
    let player: YTPlayer | null = null;
    let cancelled = false;
    let failFired = false;

    function fireFail() {
      if (!failFired) {
        failFired = true;
        onFailRef.current();
      }
    }

    const readyTimer = setTimeout(() => {
      fireFail();
    }, 10000);

    loadYTApi().then(() => {
      if (cancelled || !divRef.current) return;
      player = new window.YT.Player(divRef.current, {
        width: 960,
        height: 540,
        host: "https://www.youtube-nocookie.com",
        // rel: 0 keeps end-screen suggestions on FDA's own channel.
        playerVars: { rel: 0, playsinline: 1, iv_load_policy: 3 },
        events: {
          onReady: (e) => {
            clearTimeout(readyTimer);
            e.target.loadVideoById({
              videoId: clip.video_id,
              startSeconds: clip.start_second,
              endSeconds: clip.end_second,
            });
            onPlayerReady(e.target);
          },
          onError: () => {
            fireFail();
          },
          onStateChange: (e) => {
            onStateRef.current(e.data);
          },
        },
      });
    }).catch(() => {
      // The YouTube script did not load: show the fallback now, not after 10 s.
      if (cancelled) return;
      clearTimeout(readyTimer);
      fireFail();
    });

    return () => {
      cancelled = true;
      clearTimeout(readyTimer);
      if (player) {
        try {
          player.destroy();
        } catch (_) {
          // ignore
        }
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clip.id]);

  return <div ref={divRef} />;
}

// ---------------------------------------------------------------------------
// Screen-reader announcement helper
// ---------------------------------------------------------------------------

function srMessageFor(r: AskResponse): string {
  if (r.status === "play") return "Loading the clip.";
  if (r.status === "invalid") {
    if (r.reason === "too_long") return "Please keep your question under 500 characters.";
    return "Please type a question.";
  }
  if (r.status === "silent") return r.message;
  if (r.status === "resting") return r.message;
  if (r.status === "card") return r.card.lines[0] ?? "";
  return "";
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Channel change component
// ---------------------------------------------------------------------------

function ChannelChange() {
  return (
    <div className="player channel-change" aria-hidden="true">
      <svg
        className="channel-static"
        width="100%"
        height="100%"
        xmlns="http://www.w3.org/2000/svg"
      >
        <filter id="static-noise">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="1" />
        </filter>
        <rect width="100%" height="100%" filter="url(#static-noise)" opacity="0.08" />
      </svg>
    </div>
  );
}

export default function Home() {
  const [reduceEffects, setReduceEffects] = useState(false);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [archive, setArchive] = useState<Archive | null>(null);
  const [meetingId, setMeetingId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [srMessage, setSrMessage] = useState("");
  const [pendingNotice, setPendingNotice] = useState<Notice | null>(null);
  const [playerRef, setPlayerRef] = useState<YTPlayer | null>(null);
  const [playerState, setPlayerState] = useState<number | null>(null);
  const playerStateRef = useRef<number | null>(null);
  const [showTapToPlay, setShowTapToPlay] = useState(false);
  const tapTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [highlightIndex, setHighlightIndex] = useState(-1);
  const [currentTime, setCurrentTime] = useState<number | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const wordsRef = useRef<HTMLParagraphElement>(null);
  const lastRequestRef = useRef<AskRequest | null>(null);
  const retryRef = useRef<RetryTarget | null>(null);
  // Meeting list for the deck: a failed load shows a line with "Try again".
  const [meetingsStatus, setMeetingsStatus] = useState<"loading" | "ok" | "failed" | "retrying">("loading");
  const meetingsGenRef = useRef(0);
  const resultDivRef = useRef<HTMLDivElement>(null);
  const lastScrolledResultRef = useRef<AskResponse | null>(null);
  const safetyCardRef = useRef<HTMLDivElement>(null);
  const lastFocusedCardRef = useRef<AskResponse | null>(null);
  const latestRef = useRef(makeLatest());

  const [failedClipId, setFailedClipId] = useState<string | null>(null);

  // Answer moment state
  // phase: null | "tuning" | "channel" | "play"
  const [spinTo, setSpinTo] = useState<string | null>(null);
  const [answerPhase, setAnswerPhase] = useState<null | "tuning" | "channel" | "play">(null);
  const tuningTimersRef = useRef<ReturnType<typeof setTimeout>[]>([]);
  const latestAnswerRef = useRef(0);

  // ASR (Ask out loud) state
  const [micReady, setMicReady] = useState<boolean | null>(null);
  const [listening, setListening] = useState(false);
  const [asrLoading, setAsrLoading] = useState(false);
  const [asrNote, setAsrNote] = useState<string | null>(null);
  const asrStreamRef = useRef<MediaStream | null>(null);
  const asrHandleRef = useRef<{ stop(): Promise<void> } | null>(null);
  const asrGenRef = useRef(0);
  const asrInitDoneRef = useRef(false);
  const asrPrepareRef = useRef<Promise<void> | null>(null);
  const asrWaitGenRef = useRef<number | null>(null);
  const asrProgressNoteRef = useRef("Getting IBM Granite Speech ready: 0%");
  const asrCancelWaitRef = useRef<(() => void) | null>(null);
  const asrAttemptGenRef = useRef<number | null>(null);
  const questionInputRef = useRef<HTMLInputElement>(null);

  // Question that produced the current result (null when opened via ?clip=)
  const [lastQuestion, setLastQuestion] = useState<string | null>(null);

  // Copy link state: "idle" | "copied" | "fallback"
  const [copyState, setCopyState] = useState<"idle" | "copied" | "fallback">("idle");
  const [copyFallbackUrl, setCopyFallbackUrl] = useState<string | null>(null);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Reduced motion / reduce-effects state
  const reducedMotionRef = useRef(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    reducedMotionRef.current = mq.matches;
    const stored = localStorage.getItem(STORAGE_KEY);
    const initial = reduceEffectsFrom(stored, mq.matches);
    setReduceEffects(initial);
    if (initial) document.documentElement.classList.add("reduce-effects");
    const handler = (e: MediaQueryListEvent) => {
      reducedMotionRef.current = e.matches;
      const s = localStorage.getItem(STORAGE_KEY);
      const next = reduceEffectsFrom(s, e.matches);
      setReduceEffects(next);
      document.documentElement.classList.toggle("reduce-effects", next);
    };
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  function toggleReduceEffects() {
    const next = !reduceEffects;
    setReduceEffects(next);
    localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
    document.documentElement.classList.toggle("reduce-effects", next);
  }

  function isReducedEffects() {
    if (reducedMotionRef.current) return true;
    if (typeof document !== "undefined" && document.documentElement.classList.contains("reduce-effects")) return true;
    return false;
  }

  function clearTuningTimers() {
    for (const t of tuningTimersRef.current) clearTimeout(t);
    tuningTimersRef.current = [];
  }

  // Loader state: 2 jobs (meetings fetch, fonts)
  const [loaderDone, setLoaderDone] = useState(0);
  const [loaderGone, setLoaderGone] = useState(false);
  const loaderJobsRef = useRef({ meetings: false, fonts: false });

  function bumpLoader(job: keyof typeof loaderJobsRef.current) {
    if (loaderJobsRef.current[job]) return;
    loaderJobsRef.current[job] = true;
    setLoaderDone((n) => n + 1);
  }

  // A shared clip (or its outage card) can arrive before the meeting list.
  // The overlay is already hidden for that render (startupOverlayShown); end
  // it for good, so a retry that clears the answer cannot bring it back over
  // the player.
  useEffect(() => {
    if (result !== null && !loaderGone) setLoaderGone(true);
  }, [result, loaderGone]);

  // Prefill runs once after meetings load
  const prefillDoneRef = useRef(false);

  // Load the meeting list. A deadline, a network error or an empty list marks
  // it failed, and the line under the deck offers "Try again".
  function loadMeetings(retry: boolean) {
    const gen = ++meetingsGenRef.current;
    setMeetingsStatus(retry ? "retrying" : "loading");
    fetchJsonWithDeadline("/api/meetings", {}, MEETINGS_DEADLINE_MS)
      .then((data) => {
        if (meetingsGenRef.current !== gen) return;
        const list = meetingListFrom(data);
        if (!list) {
          setMeetingsStatus("failed");
          bumpLoader("meetings");
          return;
        }
        const loaded: Meeting[] = list.meetings;
        setMeetings(loaded);
        setArchive(list.archive);
        setMeetingsStatus("ok");
        if (!prefillDoneRef.current) {
          prefillDoneRef.current = true;
          const ids = loaded.map((m) => m.meeting_id);
          const { question: q, meetingId: mid } = prefillFrom(window.location.search, ids);
          // After a retry the person may have typed already; keep what they typed.
          if (q) setQuestion((cur) => cur || q);
          if (mid) {
            // Nothing can be picked before the list loads, so the deck turns to it too.
            setMeetingId((cur) => cur ?? mid);
            setSpinTo(mid);
          }
        }
        bumpLoader("meetings");
      })
      .catch(() => {
        if (meetingsGenRef.current !== gen) return;
        setMeetingsStatus("failed");
        bumpLoader("meetings");
      });
  }

  // Fetch meetings on mount
  useEffect(() => {
    loadMeetings(false);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // document.fonts.ready job
  useEffect(() => {
    document.fonts.ready.then(() => bumpLoader("fonts"));
  }, []);

  // Check mic/GPU support after mount (never runs on server)
  useEffect(() => {
    const hasGpu = "gpu" in navigator;
    if (!micSupported({ hasGpu, userAgent: navigator.userAgent })) {
      setMicReady(false);
      return;
    }
    (navigator as Navigator & { gpu: { requestAdapter(): Promise<unknown> } }).gpu
      .requestAdapter()
      .then((adapter) => setMicReady(adapter !== null))
      .catch(() => setMicReady(false));
  }, []);

  // Cleanup ASR on unmount
  useEffect(() => {
    return () => {
      asrGenRef.current++;
      if (asrHandleRef.current) {
        asrHandleRef.current.stop().catch(() => {});
        asrHandleRef.current = null;
      }
      if (asrStreamRef.current) {
        for (const track of asrStreamRef.current.getTracks()) track.stop();
        asrStreamRef.current = null;
      }
    };
  }, []);

  // Scroll word window to keep the active word in the middle line
  useEffect(() => {
    const el = wordsRef.current;
    if (!el) return;
    if (highlightIndex < 0) {
      el.scrollTop = 0;
      return;
    }
    const mark = el.querySelector("mark");
    if (!mark) return;
    const lh = parseFloat(getComputedStyle(el).lineHeight);
    const top = scrollTopFor((mark as HTMLElement).offsetTop, lh);
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: no-preference)").matches;
    if (prefersReduced) {
      el.scrollTo({ top, behavior: "smooth" });
    } else {
      el.scrollTop = top;
    }
  }, [highlightIndex]);

  // Polling highlight + timecode
  useEffect(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (!playerRef || result?.status !== "play") {
      setHighlightIndex(-1);
      setCurrentTime(null);
      return;
    }
    const clip = (result as Extract<AskResponse, { status: "play" }>).clip;
    intervalRef.current = setInterval(() => {
      try {
        const t = playerRef.getCurrentTime();
        setHighlightIndex(activeWordIndex(clip.word_times, t));
        setCurrentTime(t);
      } catch (_) {
        // player may have been destroyed
      }
    }, 100);
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [playerRef, result]);

  // Scroll result into view once per new result (play, silent, card)
  useEffect(() => {
    if (!result) return;
    if (result.status !== "play" && result.status !== "silent" && result.status !== "card") return;
    if (lastScrolledResultRef.current === result) return;
    if (result.status === "play" && answerPhase !== "play") return;
    lastScrolledResultRef.current = result;
    const doScroll = () => {
      const el = resultDivRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.bottom <= window.innerHeight) return;
      const behavior = (reducedMotionRef.current || (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches)) ? "auto" : "smooth";
      const block = rect.height > window.innerHeight ? "start" : "end";
      el.scrollIntoView({ behavior, block });
    };
    if (result.status === "play") {
      requestAnimationFrame(() => { requestAnimationFrame(doScroll); });
    } else {
      requestAnimationFrame(doScroll);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result, answerPhase]);

  // Move focus to a new safety card once, so a re-render does not steal focus again
  useEffect(() => {
    if (!result || result.status !== "card") return;
    if (lastFocusedCardRef.current === result) return;
    lastFocusedCardRef.current = result;
    safetyCardRef.current?.focus({ preventScroll: true });
  }, [result]);

  // Toggle html.safety class when a card is shown/hidden
  useEffect(() => {
    const isCard = result?.status === "card";
    document.documentElement.classList.toggle("safety", isCard);
    return () => {
      document.documentElement.classList.remove("safety");
    };
  }, [result]);

  // Destroy old player before new result
  const destroyPlayer = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (playerRef) {
      try {
        playerRef.destroy();
      } catch (_) {
        // ignore
      }
      setPlayerRef(null);
    }
    setHighlightIndex(-1);
    setCurrentTime(null);
  }, [playerRef]);

  // Shared tail: apply a received AskResponse (sets result, SR, tuning animation).
  // answerId guards the tuning timers; pass 0 to skip that guard.
  // cardNotice is merged into pendingNotice for play results when present.
  const applyResult = useCallback(
    (data: AskResponse, answerId: number, cardNotice?: Notice | null) => {
      setResult(data);
      setSrMessage(srMessageFor(data));
      if (cardNotice && data.status === "play") {
        const merged = mergeNotice(cardNotice, data.notice);
        setPendingNotice(merged);
      }
      if (data.status === "play") {
        const mid = meetingIdOf(data.clip.id);
        setSpinTo(mid);
        if (isReducedEffects()) {
          setAnswerPhase("play");
        } else {
          setAnswerPhase("tuning");
          const t1 = setTimeout(() => {
            if (answerId !== 0 && latestAnswerRef.current !== answerId) return;
            setAnswerPhase("channel");
            const t2 = setTimeout(() => {
              if (answerId !== 0 && latestAnswerRef.current !== answerId) return;
              setAnswerPhase("play");
            }, 450);
            tuningTimersRef.current.push(t2);
          }, 600);
          tuningTimersRef.current.push(t1);
        }
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  // A request is starting (a typed question, an example, a card button, a
  // shared clip). Cancel any Ask out loud attempt in progress, so it cannot
  // later move focus off the answer (or a safety card) or start dictation
  // that rewrites the box. The speech-model load itself keeps going, and a
  // later mic tap may reuse it. Uses refs only, so a stale closure is safe.
  function cancelSpeech() {
    const attempted = asrAttemptGenRef.current !== null && asrAttemptGenRef.current === asrGenRef.current;
    if (!attempted) return;
    asrGenRef.current++;
    asrAttemptGenRef.current = null;
    asrWaitGenRef.current = null;
    if (asrCancelWaitRef.current) {
      asrCancelWaitRef.current();
      asrCancelWaitRef.current = null;
    }
    if (asrHandleRef.current) {
      asrHandleRef.current.stop().catch(() => {});
      asrHandleRef.current = null;
    }
    if (asrStreamRef.current) {
      for (const track of asrStreamRef.current.getTracks()) track.stop();
      asrStreamRef.current = null;
    }
    setListening(false);
    setAsrLoading(false);
    setAsrNote(null);
  }

  const sendRequest = useCallback(
    async (req: AskRequest, cardNotice?: Notice | null) => {
      cancelSpeech();
      // Warm up the player script; if it fails, the player shows its fallback.
      loadYTApi().catch(() => {});
      // Cancel any in-progress tuning phase
      clearTuningTimers();
      setAnswerPhase(null);
      setSpinTo(null);
      destroyPlayer();
      setFailedClipId(null);
      setResult(null);
      setCopyState("idle");
      setCopyFallbackUrl(null);
      if (copyTimerRef.current) { clearTimeout(copyTimerRef.current); copyTimerRef.current = null; }
      setPendingNotice(null);
      setPlayerState(null);
      playerStateRef.current = null;
      setShowTapToPlay(false);
      if (tapTimerRef.current) { clearTimeout(tapTimerRef.current); tapTimerRef.current = null; }
      setWaiting(true);
      lastRequestRef.current = req;
      retryRef.current = { kind: "ask", request: req };
      setLastQuestion(req.question.trim() || null);
      const n = latestRef.current.next();
      const answerId = ++latestAnswerRef.current;
      try {
        // One limit over the headers and the body: a reply that stalls halfway
        // still ends in the outage card.
        const data: unknown = await fetchJsonWithDeadline(
          "/api/ask",
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(req),
          },
          ASK_DEADLINE_MS
        );
        if (!latestRef.current.isLatest(n)) return;
        if (!isAnswer(data)) throw new Error("Unexpected reply from /api/ask");
        applyResult(data as AskResponse, answerId, cardNotice);
      } catch (_) {
        // Deadline, network error or an unreadable reply: the outage card keeps
        // 911 and 988 on screen, and its Try again sends the question again.
        if (!latestRef.current.isLatest(n)) return;
        applyResult(offlineResult(), answerId);
      } finally {
        if (!latestRef.current.isLatest(n)) return;
        setWaiting(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [destroyPlayer, applyResult]
  );

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Enter in the box must not send half-heard words while dictation listens.
    if (askDisabled({ waiting, listening })) return;
    sendRequest({ question, meeting_id: meetingId, not_now: false });
  };

  async function loadScript(src: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => resolve();
      s.onerror = () => reject(new Error("Script load failed: " + src));
      document.head.appendChild(s);
    });
  }

  // Progress notes come from the shared load below. Only the tap that is
  // still waiting on it may show them, so a timed-out wait keeps its note.
  function asrNoteIfWaiting(text: string) {
    asrProgressNoteRef.current = text;
    if (asrWaitGenRef.current !== null && asrWaitGenRef.current === asrGenRef.current) {
      setAsrNote(text);
    }
  }

  // Load the speech engine scripts and the model, once. The promise is kept,
  // so a tap after a slow first load waits on the same work instead of
  // starting it again. A failed load is forgotten, so the next tap starts over.
  function prepareAsr(): Promise<void> {
    if (!asrPrepareRef.current) {
      const p = (async () => {
        if (!window.GraniteEngine) {
          asrNoteIfWaiting("Getting IBM Granite Speech ready: 0%");
          await loadScript("/ort/ort.all.min.js");
          await loadScript("/granite-engine.js");
        }
        asrNoteIfWaiting(
          "Getting IBM Granite Speech ready: 0%\nIBM Granite Speech runs on this computer. Your voice is never sent anywhere."
        );
        await window.GraniteEngine.init({
          onProgress: (prog) => {
            const pct = prog.cached ? 100 : Math.round(prog.pct || 0);
            asrNoteIfWaiting(
              "Getting IBM Granite Speech ready: " +
                pct +
                "%\nIBM Granite Speech runs on this computer. Your voice is never sent anywhere."
            );
          },
        });
      })();
      asrPrepareRef.current = p;
      p.then(
        () => {
          asrInitDoneRef.current = true;
        },
        () => {
          if (asrPrepareRef.current === p) asrPrepareRef.current = null;
        }
      );
    }
    return asrPrepareRef.current;
  }

  async function handleAsrClick() {
    // If already listening, stop
    if (listening) {
      const gen = asrGenRef.current;
      setListening(false);
      setAsrNote("Check the words, then tap Ask.");
      // Take this session's handle and stream before awaiting: the button is usable
      // again at once, and a new tap must not have its own stream stopped here.
      const handle = asrHandleRef.current;
      const stream = asrStreamRef.current;
      asrHandleRef.current = null;
      asrStreamRef.current = null;
      if (handle) await handle.stop().catch(() => {});
      if (stream) for (const track of stream.getTracks()) track.stop();
      if (asrGenRef.current === gen) {
        questionInputRef.current?.focus();
      }
      return;
    }

    setAsrLoading(true);
    const gen = ++asrGenRef.current;
    asrAttemptGenRef.current = gen;

    // Load the engine scripts and the model once. If that has not finished
    // after ASR_LOAD_LIMIT_MS, stop waiting: say so, move focus to the text box,
    // and make the mic button usable again. The load keeps going in the
    // background, so a later tap can still use it. A typed question that
    // starts meanwhile cancels this wait (cancelSpeech), clearing its timer.
    if (!asrInitDoneRef.current) {
      const alreadyLoading = asrPrepareRef.current !== null;
      asrWaitGenRef.current = gen;
      if (alreadyLoading) setAsrNote(asrProgressNoteRef.current);
      const wait = cancellable(prepareAsr());
      asrCancelWaitRef.current = wait.cancel;
      try {
        await withDeadline(wait.promise, ASR_LOAD_LIMIT_MS);
      } catch (err) {
        if (asrCancelWaitRef.current === wait.cancel) asrCancelWaitRef.current = null;
        if (asrWaitGenRef.current === gen) asrWaitGenRef.current = null;
        if (asrGenRef.current === gen) {
          setAsrLoading(false);
          if (isDeadline(err)) {
            setAsrNote(ASR_SLOW_NOTE);
            questionInputRef.current?.focus();
          } else {
            setAsrNote("Speaking isn't working here. Type your question instead.");
          }
        }
        return;
      }
      if (asrCancelWaitRef.current === wait.cancel) asrCancelWaitRef.current = null;
      if (asrWaitGenRef.current === gen) asrWaitGenRef.current = null;
    }

    if (asrGenRef.current !== gen) return;

    setAsrLoading(false);

    // Get mic
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: false,
          autoGainControl: false,
        },
      });
    } catch (err) {
      if (asrGenRef.current !== gen) return;
      if (err instanceof DOMException && err.name === "NotAllowedError") {
        setAsrNote("Heard can't use the microphone. Type your question instead.");
      } else {
        setAsrNote("Speaking isn't working here. Type your question instead.");
      }
      return;
    }

    if (asrGenRef.current !== gen) {
      for (const track of stream.getTracks()) track.stop();
      return;
    }

    asrStreamRef.current = stream;

    let handle: { stop(): Promise<void> };
    try {
      handle = await window.GraniteEngine.startDictation({
        stream,
        onTranscript: (s) => {
          if (asrGenRef.current !== gen) return;
          setQuestion(dictationText(s));
        },
        onError: () => {
          if (asrGenRef.current !== gen) return;
          setListening(false);
          setAsrNote("Speaking isn't working here. Type your question instead.");
          if (asrStreamRef.current) {
            for (const track of asrStreamRef.current.getTracks()) track.stop();
            asrStreamRef.current = null;
          }
        },
      });
    } catch (_) {
      // Stop this attempt's own microphone even when a newer tap took over,
      // and clear the shared ref only while it still holds this stream.
      for (const track of stream.getTracks()) track.stop();
      if (asrStreamRef.current === stream) asrStreamRef.current = null;
      if (asrGenRef.current === gen) {
        setAsrNote("Speaking isn't working here. Type your question instead.");
      }
      return;
    }

    if (asrGenRef.current !== gen) {
      await handle.stop().catch(() => {});
      for (const track of stream.getTracks()) track.stop();
      // A newer tap may own the ref now; leave its stream alone.
      if (asrStreamRef.current === stream) asrStreamRef.current = null;
      return;
    }

    asrHandleRef.current = handle;
    setListening(true);
    setAsrNote("Listening. Tap Stop when you finish.");
  }

  // Load one clip by id (a shared /m/<id> link arrives as ?clip=<id>).
  // A deadline or network error shows the outage card; its Try again calls this again.
  function loadSharedClip(id: string) {
    cancelSpeech();
    clearTuningTimers();
    setAnswerPhase(null);
    setSpinTo(null);
    destroyPlayer();
    setFailedClipId(null);
    setResult(null);
    setCopyState("idle");
    setCopyFallbackUrl(null);
    if (copyTimerRef.current) { clearTimeout(copyTimerRef.current); copyTimerRef.current = null; }
    setPendingNotice(null);
    setPlayerState(null);
    playerStateRef.current = null;
    setShowTapToPlay(false);
    if (tapTimerRef.current) { clearTimeout(tapTimerRef.current); tapTimerRef.current = null; }
    setLastQuestion(null);
    setWaiting(true);
    retryRef.current = { kind: "clip", id };
    const n = latestRef.current.next();
    const answerId = ++latestAnswerRef.current;
    fetchJsonWithDeadline("/api/clip/" + encodeURIComponent(id), {}, CLIP_DEADLINE_MS)
      .then((raw: unknown) => {
        if (!latestRef.current.isLatest(n)) return;
        const status = raw && typeof raw === "object" ? (raw as { status?: unknown }).status : undefined;
        if (status === "not_found") {
          setWaiting(false);
          applyResult({ status: "invalid", reason: "not_found" }, answerId);
        } else if (status === "invalid") {
          setWaiting(false);
          applyResult({ status: "invalid", reason: "clip_invalid" }, answerId);
        } else if (isAnswer(raw)) {
          setWaiting(false);
          applyResult(raw as AskResponse, answerId);
        } else {
          throw new Error("Unexpected reply from /api/clip");
        }
      })
      .catch(() => {
        if (!latestRef.current.isLatest(n)) return;
        setWaiting(false);
        applyResult(offlineResult(), answerId);
      });
  }

  // "Try again" under the outage card: redo whatever failed, the shared clip
  // load or the question.
  function retryFailed() {
    const plan = retryAction(retryRef.current);
    if (!plan) return;
    if (plan.kind === "clip") loadSharedClip(plan.id);
    else sendRequest(plan.request);
  }

  // On first mount, check for a ?clip= parameter and load that clip directly.
  const clipLoadedRef = useRef(false);
  useEffect(() => {
    if (clipLoadedRef.current) return;
    clipLoadedRef.current = true;
    const params = new URLSearchParams(window.location.search);
    const clipParam = params.get("clip");
    if (!clipParam || !isClipId(clipParam)) return;
    loadSharedClip(clipParam);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Update sr announcement when playback actually starts
  useEffect(() => {
    if (result?.status === "play" && playerState === 1) {
      setSrMessage("Playing one person's experience.");
    }
  }, [playerState, result]);

  function handlePlayerState(state: number) {
    setPlayerState(state);
    playerStateRef.current = state;
    if (state === 1) setShowTapToPlay(false);
  }

  function handlePlayerReady(p: YTPlayer) {
    setPlayerRef(p);
    if (tapTimerRef.current) clearTimeout(tapTimerRef.current);
    tapTimerRef.current = setTimeout(() => {
      const s = playerStateRef.current;
      if (s !== 1 && s !== 3) setShowTapToPlay(true);
    }, 4000);
  }

  // ---------------------------------------------------------------------------
  // Derived display values
  // ---------------------------------------------------------------------------

  const isPlaying = result?.status === "play" && answerPhase === "play";
  const playClip = result?.status === "play" ? (result as Extract<AskResponse, { status: "play" }>).clip : null;
  const playingMeetingId = isPlaying && playerState === 1 && playClip ? meetingIdOf(playClip.id) : null;

  const timecodeStr = isPlaying && currentTime !== null
    ? formatTimecode(currentTime)
    : "--:--:--";

  const meetingYear = (() => {
    if (!isPlaying || !playClip) return "";
    const mid = meetingIdOf(playClip.id);
    const m = meetings.find((x) => x.meeting_id === mid);
    return m ? yearOf(m.date) : "";
  })();

  // ---------------------------------------------------------------------------
  // Render result area
  // ---------------------------------------------------------------------------

  function renderResult() {
    if (waiting) {
      return (
        <div className="static">
          <div className="static-message">
            <span>Searching...</span>
          </div>
        </div>
      );
    }
    if (!result) return null;

    if (result.status === "invalid") {
      if (result.reason === "too_long") return <p>Please keep your question under 500 characters.</p>;
      if (result.reason === "not_found") return <p>This clip is not available. It may have been removed.</p>;
      if (result.reason === "clip_invalid") return <p>That link is not a Heard clip.</p>;
      return <p>Please type a question.</p>;
    }

    if (result.status === "silent") {
      const lastMeetingId = lastRequestRef.current?.meeting_id ?? null;
      // Other meetings to try, closest first; never the one just searched.
      const nexts = nextMeetingButtons(result.next_meetings, lastMeetingId);
      const canBroaden = searchAllShown(lastMeetingId, nexts);
      return (
        <>
          {result.notice && <NoticeView notice={result.notice} />}
          <div className="static">
            <div className="static-message">
              <span>{result.message}</span>
              {nexts.map((nm) => (
                <button
                  key={nm.meeting_id}
                  type="button"
                  onClick={() => {
                    if (!lastRequestRef.current) return;
                    // Pick it the way the deck does (select it and turn to it),
                    // then ask again there. sendRequest clears spinTo, so set it after.
                    setMeetingId(nm.meeting_id);
                    sendRequest(nextMeetingRequest(lastRequestRef.current.question, nm.meeting_id));
                    setSpinTo(nm.meeting_id);
                  }}
                >
                  {nm.label}
                </button>
              ))}
              {canBroaden && (
                <button
                  type="button"
                  onClick={() => {
                    setMeetingId(null);
                    if (lastRequestRef.current) {
                      sendRequest({ ...lastRequestRef.current, meeting_id: null });
                    }
                  }}
                >
                  Search all meetings instead
                </button>
              )}
            </div>
          </div>
        </>
      );
    }

    if (result.status === "resting") {
      return (
        <>
          {result.notice && <NoticeView notice={result.notice} />}
          <div className="static">
            <div className="static-message">
              <span>{result.message}</span>
              <button
                type="button"
                onClick={() => {
                  if (lastRequestRef.current) sendRequest(lastRequestRef.current);
                }}
              >
                Try again
              </button>
            </div>
          </div>
        </>
      );
    }

    if (result.status === "card") {
      const { card } = result;
      let btnText: string;
      let notNow: boolean;
      if (card.label === "UNAVAILABLE") {
        btnText = "Try again";
        notNow = false;
      } else if (card.label === "DOSE_OR_MED_CHANGE" || card.label === "IDENTITY") {
        btnText = "Search the meetings anyway.";
        notNow = true;
      } else {
        btnText = "This isn't happening right now. Search the meetings anyway.";
        notNow = true;
      }
      const isEscape = card.label !== "UNAVAILABLE";
      const firstLineId = "safety-card-first-line";
      const heading = cardHeading(card.label);
      const button = (
        <button
          type="button"
          className={isEscape ? "card-escape" : undefined}
          onClick={() => {
            if (!notNow) {
              // UNAVAILABLE: redo what failed (the question, or a shared clip load).
              retryFailed();
              return;
            }
            if (lastRequestRef.current) {
              sendRequest(
                { ...lastRequestRef.current, not_now: true, ack_label: card.label },
                { lines: card.lines, links: card.links }
              );
            }
          }}
        >
          {btnText}
        </button>
      );
      return (
        <div
          className="safety-card"
          ref={safetyCardRef}
          tabIndex={-1}
          aria-labelledby={heading || card.lines.length > 0 ? firstLineId : undefined}
        >
          {heading && <p id={firstLineId} className="card-heading">{heading}</p>}
          {card.lines.map((line, i) => {
            const href = hrefForLine(line, card.links);
            // The first line names the card (or the heading does, when there is one).
            // Focus moving to the card reads it once; no role="alert", which would
            // read it a second time.
            const id = i === 0 && !heading ? firstLineId : undefined;
            return href ? (
              <a key={i} id={id} href={href}>{line}</a>
            ) : (
              <p key={i} id={id}>{line}</p>
            );
          })}
          {isEscape ? <div className="card-escape-wrap">{button}</div> : button}
        </div>
      );
    }

    if (result.status === "play") {
      const { clip, label, source_url } = result;
      const displayNotice = pendingNotice ?? result.notice;

      return (
        <>
          {displayNotice && <NoticeView notice={displayNotice} />}
          {answerPhase === "channel" && <ChannelChange />}
          {answerPhase === "play" && (
          failedClipId === clip.id ? (
            <div className="player-fallback crt">
              <p>The video did not load here.</p>
              <a
                href={watchUrlAt(clip.video_id, clip.start_second)}
                target="_blank"
                rel="noopener noreferrer"
              >
                Open on YouTube at this second
              </a>
            </div>
          ) : (
            <>
              <div className="player">
                <YouTubePlayer
                  clip={clip}
                  onPlayerReady={handlePlayerReady}
                  onFail={() => setFailedClipId(clip.id)}
                  onState={handlePlayerState}
                />
              </div>
              {showTapToPlay && (
                <button
                  type="button"
                  className="tap-to-play"
                  onClick={() => { if (playerRef) playerRef.playVideo(); }}
                >
                  Play the clip
                </button>
              )}
            </>
          )
          )}
          <p className={quoteIsFull({ failed: failedClipId === clip.id, tapToPlay: showTapToPlay, playerState }) ? "words words-full crt" : "words crt"} ref={wordsRef}>
            {clip.words.map((word, i) => {
              const isActive = i === highlightIndex;
              return isActive ? (
                <mark key={i}>{word} </mark>
              ) : (
                <span key={i}>{word} </span>
              );
            })}
          </p>
          <div className="chrome-bottom crt">
            <span>{label}</span>
            <div className="chrome-actions">
              <span>
                <a href={source_url}>Read the FDA transcript</a>
              </span>
              <span>
                {copyState === "fallback" && copyFallbackUrl ? (
                  <>
                    Share link:{" "}
                    <input
                      type="text"
                      readOnly
                      value={copyFallbackUrl}
                      onFocus={(e) => e.currentTarget.select()}
                      style={{ width: "100%" }}
                    />
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      const url = shareUrl(clip.id, window.location.origin);
                      // A late clipboard answer must not touch a newer clip.
                      const answerAt = latestAnswerRef.current;
                      copyShareLink(
                        url,
                        (u) => navigator.clipboard.writeText(u),
                        () => latestAnswerRef.current === answerAt,
                        {
                          copied: () => {
                            setCopyState("copied");
                            setCopyFallbackUrl(null);
                            if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
                            copyTimerRef.current = setTimeout(() => {
                              copyTimerRef.current = null;
                              setCopyState("idle");
                            }, 2000);
                          },
                          fallback: (u) => {
                            setCopyState("fallback");
                            setCopyFallbackUrl(u);
                          },
                        }
                      );
                    }}
                  >
                    {copyState === "copied" ? "Link copied" : "Copy link to this clip"}
                  </button>
                )}
              </span>
              <span>
                <button
                  type="button"
                  onClick={() => window.print()}
                >
                  Print for my appointment
                </button>
              </span>
            </div>
            <details className="chrome-more">
              <summary>More</summary>
              <span>
                <a
                  href={
                    "https://github.com/StephenSook/heard/issues/new?template=remove-clip.yml&title=" +
                    encodeURIComponent("Remove clip " + clip.id) +
                    "&clip=" +
                    encodeURIComponent(clip.id)
                  }
                >
                  Ask to remove this clip
                </a>
              </span>
              <span>
                {"Plays " + formatTimecode(clip.start_second) + " to " + formatTimecode(clip.end_second)}
              </span>
              {failedClipId !== clip.id && (
                <span>
                  <a
                    href={watchUrlAt(clip.video_id, clip.start_second)}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open on YouTube at this second
                  </a>
                </span>
              )}
            </details>
          </div>
          <p className="care crt">
            Not medical advice. Talk to your own care team before you change anything.
          </p>
          {(() => {
            const card = printCard({
              question: lastQuestion,
              words: clip.words,
              label,
              videoId: clip.video_id,
              startSecond: clip.start_second,
              sourceUrl: source_url,
              shareUrl: shareUrl(clip.id, typeof window !== "undefined" ? window.location.origin : ""),
            });
            return (
              <section className="print-card" aria-hidden="true">
                <h2>From Heard: one speaker's own words</h2>
                {card.question && <p>My question: {card.question}</p>}
                <blockquote>"{card.quote}"</blockquote>
                <p>{card.label}</p>
                {card.links.map((link) => (
                  <p key={link.url}>{link.text}: {link.url}</p>
                ))}
                <p>My notes for my doctor:</p>
                <div className="note-line" aria-hidden="true" />
                <div className="note-line" aria-hidden="true" />
                <div className="note-line" aria-hidden="true" />
                <div className="note-line" aria-hidden="true" />
                <div className="note-line" aria-hidden="true" />
                <div className="note-line" aria-hidden="true" />
                <p>One person's experience, not medical advice. Heard is not affiliated with or endorsed by FDA.</p>
              </section>
            );
          })()}
        </>
      );
    }

    return null;
  }

  return (
    <>
      {startupOverlayShown({ loaderGone, result }) && (
        <Loader
          done={loaderDone}
          total={2}
          onDone={() => setLoaderGone(true)}
        />
      )}
    <div className="stage">
      <div className="tv">
        <main className="screen">
          <h1 className="sr-only">Heard: hear patients from FDA meetings</h1>
          <div className="chrome-top crt">
            <span className="brand">HEARD</span>
            <div className="timecode-block">
              <span className="timecode">{timecodeStr}</span>
              {meetingYear && <span className="year">{meetingYear}</span>}
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={reduceEffects}
              className="reduce-effects-switch"
              onClick={toggleReduceEffects}
            >
              Reduce effects <span aria-hidden="true">{reduceEffects ? "On" : "Off"}</span>
            </button>
          </div>

          <p className="crt">Ask a health question. Hear a patient who answered it at an FDA meeting.</p>

          <Deck
            meetings={meetings}
            selectedId={meetingId}
            onSelect={(id) => setMeetingId(id)}
            spinTo={spinTo}
            playingId={playingMeetingId}
          />

          {(meetingsStatus === "failed" || meetingsStatus === "retrying") && (
            <p className="scope crt">
              {meetingsStatus === "failed" ? (
                <>
                  The meeting list did not load.{" "}
                  <button type="button" onClick={() => loadMeetings(true)}>Try again</button>
                </>
              ) : (
                <>Loading the meeting list...</>
              )}
            </p>
          )}

          {meetings.length > 0 && (
            <p className="scope crt">
              {meetingId === null ? (
                <>Pick a condition, or let Heard pick from {meetings.length} meetings.</>
              ) : (() => {
                const sel = meetings.find((m) => m.meeting_id === meetingId);
                if (!sel) return null;
                const len = formatLength(sel.video_seconds ?? null);
                const link = reportLink(sel);
                return (
                  <>
                    Searching only: {sel.condition}, {sel.date}
                    {" "}
                    <button type="button" onClick={() => setMeetingId(null)}>Search all</button>
                    {(len || link) && (
                      <span className="scope-meta">
                        {len && <span>{len}</span>}
                        {link && (
                          <a href={link.href} target="_blank" rel="noopener noreferrer">{link.text}</a>
                        )}
                      </span>
                    )}
                  </>
                );
              })()}
            </p>
          )}

          {meetings.length > 0 && (
            <div className="meeting-picker-row">
              <label htmlFor="meeting-picker">Meeting</label>
              <select
                id="meeting-picker"
                value={meetingId ?? ""}
                onChange={(e) => setMeetingId(e.target.value === "" ? null : e.target.value)}
              >
                <option value="">All meetings</option>
                {meetings.map((m) => (
                  <option key={m.meeting_id} value={m.meeting_id}>
                    {m.condition}, {m.date.slice(0, 4)}
                  </option>
                ))}
              </select>
            </div>
          )}

          <form className="crt" onSubmit={handleSubmit}>
            <div className="question-row">
              <label htmlFor="question-input">Your question</label>
              <input
                ref={questionInputRef}
                id="question-input"
                type="text"
                autoComplete="off"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={waiting}
                placeholder="Type your question"
              />
              {micReady === true && (
                <button
                  type="button"
                  aria-pressed={listening}
                  aria-busy={asrLoading}
                  disabled={waiting || asrLoading}
                  onClick={handleAsrClick}
                >
                  {listening ? "Stop" : "Ask out loud"}
                </button>
              )}
              <button type="submit" disabled={askDisabled({ waiting, listening })} style={{ minWidth: "7em" }}>
                {waiting ? "Searching..." : "Ask"}
              </button>
            </div>
            {asrNote && (
              <p className="asr-note">
                {asrNote.split("\n").map((line, i) => (
                  <span key={i}>{line}<br /></span>
                ))}
              </p>
            )}
          </form>

          {result === null && !waiting && (
            <div className="examples-row">
              <span className="examples-label">Try one:</span>
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.meeting_id}
                  type="button"
                  className="examples-btn"
                  onClick={() => {
                    setMeetingId(ex.meeting_id);
                    setQuestion(ex.question);
                    sendRequest({ question: ex.question, meeting_id: ex.meeting_id, not_now: false });
                  }}
                >
                  {ex.label}
                </button>
              ))}
            </div>
          )}

          <span className="sr-only" role="status">{srMessage}</span>
          <div ref={resultDivRef}>{renderResult()}</div>

          <footer>
            <p>Heard is not affiliated with or endorsed by FDA.</p>
            <p><a href="https://github.com/StephenSook/heard">Source code</a></p>
            <p><a href="/evidence">How we measured</a></p>
            <p><a href="/judge">For judges</a></p>
            <p><a href="/privacy">Privacy and terms</a></p>
          </footer>
        </main>
      </div>
    </div>
    </>
  );
}
