"use client";

import { useEffect, useRef, useState, useCallback } from "react";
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
import { formatLength, reportLink, archiveLine } from "../lib/backlabel.mjs";
import { shareUrl, isClipId } from "../lib/share.mjs";
import { nextLabel, meetingOf } from "../lib/more.mjs";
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
  | { status: "silent"; message: string; notice?: Notice }
  | { status: "resting"; message: string; notice: Notice | null }
  | { status: "card"; card: { label: string; play: false; lines: string[]; links: string[] } }
  | {
      status: "play";
      clip: ClipData;
      label: string;
      source_url: string;
      notice: Notice | null;
    };

type ClipApiResponse =
  | AskResponse
  | { status: "not_found" }
  | { status: "invalid" };

// ---------------------------------------------------------------------------
// YT IFrame API global types
// ---------------------------------------------------------------------------

declare global {
  interface Window {
    YT: {
      Player: new (
        el: HTMLElement,
        opts: {
          width: number;
          height: number;
          host?: string;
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

let ytApiLoaded = false;
let ytApiReady = false;
const ytReadyCallbacks: (() => void)[] = [];

function loadYTApi(): Promise<void> {
  return new Promise((resolve) => {
    if (ytApiReady) {
      resolve();
      return;
    }
    ytReadyCallbacks.push(resolve);
    if (!ytApiLoaded) {
      ytApiLoaded = true;
      const prev = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        ytApiReady = true;
        if (prev) prev();
        for (const cb of ytReadyCallbacks.splice(0)) cb();
      };
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      document.head.appendChild(script);
    }
  });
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
  const lastRequestRef = useRef<{ question: string; meeting_id: string | null; not_now: boolean; ack_label?: string } | null>(null);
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

  // Copy link state: "idle" | "copied" | "fallback"
  const [copyState, setCopyState] = useState<"idle" | "copied" | "fallback">("idle");
  const [copyFallbackUrl, setCopyFallbackUrl] = useState<string | null>(null);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // "Hear more patients" state
  type PlayResult = Extract<AskResponse, { status: "play" }>;
  const [fromAsk, setFromAsk] = useState(false);
  const playedQuestionRef = useRef("");
  const playedMeetingRef = useRef("");
  const playedNotNowRef = useRef(false);
  const playedAckLabelRef = useRef<string | undefined>(undefined);
  // moreQueue[0] = original play, moreQueue[1..] = clips from /api/more
  const [moreQueue, setMoreQueue] = useState<PlayResult[]>([]);
  const [moreIndex, setMoreIndex] = useState(0);
  const [moreEmpty, setMoreEmpty] = useState(false);
  const [moreWaiting, setMoreWaiting] = useState(false);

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

  // Prefill runs once after meetings load
  const prefillDoneRef = useRef(false);

  // Fetch meetings on mount
  useEffect(() => {
    fetch("/api/meetings")
      .then((r) => r.json())
      .then((data) => {
        const loaded: Meeting[] = data.meetings ?? [];
        setMeetings(loaded);
        setArchive(data.archive ?? null);
        if (!prefillDoneRef.current) {
          prefillDoneRef.current = true;
          const ids = loaded.map((m) => m.meeting_id);
          const { question: q, meetingId: mid } = prefillFrom(window.location.search, ids);
          if (q) setQuestion(q);
          if (mid) setMeetingId(mid);
        }
        bumpLoader("meetings");
      })
      .catch(() => {
        setMeetings([]);
        bumpLoader("meetings");
      });
  }, []);

  // document.fonts.ready job
  useEffect(() => {
    document.fonts.ready.then(() => bumpLoader("fonts"));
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

  const sendRequest = useCallback(
    async (req: { question: string; meeting_id: string | null; not_now: boolean; ack_label?: string }, cardNotice?: Notice | null) => {
      loadYTApi();
      // Cancel any in-progress tuning phase
      clearTuningTimers();
      setAnswerPhase(null);
      setSpinTo(null);
      destroyPlayer();
      setFailedClipId(null);
      setResult(null);
      setCopyState("idle");
      setCopyFallbackUrl(null);
      setPendingNotice(null);
      setPlayerState(null);
      playerStateRef.current = null;
      setShowTapToPlay(false);
      if (tapTimerRef.current) { clearTimeout(tapTimerRef.current); tapTimerRef.current = null; }
      // Clear chorus state on a new question
      setFromAsk(false);
      setMoreQueue([]);
      setMoreIndex(0);
      setMoreEmpty(false);
      setMoreWaiting(false);
      setWaiting(true);
      lastRequestRef.current = req;
      const n = latestRef.current.next();
      const answerId = ++latestAnswerRef.current;
      try {
        const r = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(req),
        });
        const data: AskResponse = await r.json();
        if (!latestRef.current.isLatest(n)) return;
        if (data.status === "play") {
          setFromAsk(true);
          playedQuestionRef.current = req.question;
          playedMeetingRef.current = meetingOf(data.clip.id);
          playedNotNowRef.current = req.not_now;
          playedAckLabelRef.current = req.ack_label;
        } else {
          setFromAsk(false);
        }
        applyResult(data, answerId, cardNotice);
      } catch (_) {
        if (!latestRef.current.isLatest(n)) return;
        const offlineResult: AskResponse = { status: "card", card: UNAVAILABLE_CARD as { label: string; play: false; lines: string[]; links: string[] } };
        setFromAsk(false);
        applyResult(offlineResult, answerId);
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
    sendRequest({ question, meeting_id: meetingId, not_now: false });
  };

  // POST /api/more and display the first result from the chorus queue.
  const sendMore = useCallback(
    async (currentPlay: PlayResult) => {
      setMoreWaiting(true);
      const body = {
        question: playedQuestionRef.current,
        played_meeting: playedMeetingRef.current,
        not_now: playedNotNowRef.current,
        ack_label: playedAckLabelRef.current,
      };
      try {
        const r = await fetch("/api/more", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const data: unknown = await r.json();
        const d = data as { status: string; clips?: AskResponse[]; message?: string; notice?: Notice | null; card?: { label: string; play: false; lines: string[]; links: string[] } };
        if (d.status === "more") {
          const clips = (d.clips ?? []) as PlayResult[];
          if (clips.length === 0) {
            setMoreEmpty(true);
          } else {
            const queue: PlayResult[] = [currentPlay, ...clips];
            setMoreQueue(queue);
            setMoreIndex(1);
            setFromAsk(false);
            setMoreEmpty(false);
            destroyPlayer();
            setFailedClipId(null);
            setPlayerState(null);
            playerStateRef.current = null;
            setShowTapToPlay(false);
            const answerId = ++latestAnswerRef.current;
            applyResult(queue[1] as AskResponse, answerId);
          }
        } else {
          // card or resting: show through normal path
          setFromAsk(false);
          const answerId = ++latestAnswerRef.current;
          applyResult(data as AskResponse, answerId);
        }
      } catch (_) {
        setMoreEmpty(true);
      } finally {
        setMoreWaiting(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [applyResult, destroyPlayer]
  );

  // On first mount, check for a ?clip= parameter and load that clip directly.
  const clipLoadedRef = useRef(false);
  useEffect(() => {
    if (clipLoadedRef.current) return;
    clipLoadedRef.current = true;
    const params = new URLSearchParams(window.location.search);
    const clipParam = params.get("clip");
    if (!clipParam || !isClipId(clipParam)) return;
    clearTuningTimers();
    setAnswerPhase(null);
    setSpinTo(null);
    setFailedClipId(null);
    setResult(null);
    setPendingNotice(null);
    setPlayerState(null);
    playerStateRef.current = null;
    setShowTapToPlay(false);
    setWaiting(true);
    fetch("/api/clip/" + encodeURIComponent(clipParam))
      .then((r) => r.json())
      .then((raw: ClipApiResponse) => {
        setWaiting(false);
        if (raw.status === "not_found") {
          const r: AskResponse = { status: "invalid", reason: "not_found" };
          applyResult(r, 0);
        } else if (raw.status === "invalid") {
          const r: AskResponse = { status: "invalid", reason: "clip_invalid" };
          applyResult(r, 0);
        } else {
          applyResult(raw as AskResponse, 0);
        }
      })
      .catch(() => {
        setWaiting(false);
        const offlineResult: AskResponse = { status: "card", card: UNAVAILABLE_CARD as { label: string; play: false; lines: string[]; links: string[] } };
        applyResult(offlineResult, 0);
      });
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
    if (!result) return null;

    if (result.status === "invalid") {
      if (result.reason === "too_long") return <p>Please keep your question under 500 characters.</p>;
      if (result.reason === "not_found") return <p>This clip is not available. It may have been removed.</p>;
      if (result.reason === "clip_invalid") return <p>That link is not a Heard clip.</p>;
      return <p>Please type a question.</p>;
    }

    if (result.status === "silent") {
      const canBroaden =
        lastRequestRef.current != null &&
        lastRequestRef.current.meeting_id != null;
      return (
        <>
          {result.notice && <NoticeView notice={result.notice} />}
          <div className="static">
            <div className="static-message">
              <span>{result.message}</span>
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
      const button = (
        <button
          type="button"
          className={isEscape ? "card-escape" : undefined}
          onClick={() => {
            if (lastRequestRef.current) {
              const extra = notNow ? { not_now: true, ack_label: card.label } : { not_now: false };
              sendRequest(
                { ...lastRequestRef.current, ...extra },
                notNow ? { lines: card.lines, links: card.links } : null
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
          aria-labelledby={card.lines.length > 0 ? firstLineId : undefined}
        >
          {card.lines.map((line, i) => {
            const href = hrefForLine(line, card.links);
            // The first line names the card. Focus moving to the card reads it once;
            // no role="alert", which would read it a second time.
            const id = i === 0 ? firstLineId : undefined;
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
            {moreQueue.length > 0 && (
              <span className="more-index">{nextLabel(moreIndex, moreQueue.length)}</span>
            )}
            <span>{label}</span>
            <span>
              <a href={source_url}>Read the FDA transcript</a>
            </span>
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
                    navigator.clipboard.writeText(url).then(
                      () => {
                        setCopyState("copied");
                        setCopyFallbackUrl(null);
                        if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
                        copyTimerRef.current = setTimeout(() => setCopyState("idle"), 2000);
                      },
                      () => {
                        setCopyState("fallback");
                        setCopyFallbackUrl(url);
                      }
                    );
                  }}
                >
                  {copyState === "copied" ? "Link copied" : "Copy link to this clip"}
                </button>
              )}
            </span>
            <span>
              {"Plays " + formatTimecode(clip.start_second) + " to " + formatTimecode(clip.end_second)}
            </span>
            <span>
              <a
                href={watchUrlAt(clip.video_id, clip.start_second)}
                target="_blank"
                rel="noopener noreferrer"
              >
                Open on YouTube at this second
              </a>
            </span>
          </div>
          {moreEmpty && (
            <p className="more-empty crt">
              No other meeting had a clear answer to this question.
            </p>
          )}
          {!moreEmpty && moreQueue.length > 0 && moreIndex < moreQueue.length - 1 && (
            <button
              type="button"
              className="more-btn"
              onClick={() => {
                const next = moreIndex + 1;
                destroyPlayer();
                setFailedClipId(null);
                setPlayerState(null);
                playerStateRef.current = null;
                setShowTapToPlay(false);
                setMoreIndex(next);
                const answerId = ++latestAnswerRef.current;
                applyResult(moreQueue[next] as AskResponse, answerId);
              }}
            >
              Next patient
            </button>
          )}
          {!moreEmpty && !moreQueue.length && fromAsk && !waiting && !moreWaiting && (
            <button
              type="button"
              className="more-btn"
              onClick={() => sendMore(result as PlayResult)}
            >
              Hear more patients
            </button>
          )}
          {moreWaiting && (
            <p className="more-waiting crt">Looking in other meetings...</p>
          )}
          <p className="care crt">
            Not medical advice. Talk to your own care team before you change anything.
          </p>
        </>
      );
    }

    return null;
  }

  return (
    <>
      {!loaderGone && (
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

          {meetings.length > 0 && (() => {
            if (meetingId !== null) {
              const sel = meetings.find((m) => m.meeting_id === meetingId);
              if (!sel) return null;
              const len = formatLength(sel.video_seconds ?? null);
              const link = reportLink(sel);
              if (!len && !link) return null;
              return (
                <p className="scope crt">
                  {len}{len && link ? " -- " : ""}{link ? (
                    <a href={link.href} target="_blank" rel="noopener noreferrer">{link.text}</a>
                  ) : null}
                </p>
              );
            }
            const line = archiveLine(archive);
            if (!line) return null;
            return <p className="scope crt">{line}</p>;
          })()}

          {meetings.length > 0 && (
            <p className="scope crt">
              {meetingId === null ? (
                <>Heard will pick the closest of {meetings.length} meetings. Pick yours on the deck to choose it yourself.</>
              ) : (() => {
                const sel = meetings.find((m) => m.meeting_id === meetingId);
                if (!sel) return null;
                return (
                  <>
                    Searching only: {sel.condition}, {sel.date}
                    {" "}
                    <button type="button" onClick={() => setMeetingId(null)}>Search all</button>
                  </>
                );
              })()}
            </p>
          )}

          <form className="crt" onSubmit={handleSubmit}>
            <div className="question-row">
              <label htmlFor="question-input">Your question</label>
              <input
                id="question-input"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={waiting}
                placeholder="Type your question"
              />
              <button type="submit" disabled={waiting}>
                {waiting ? "Listening..." : "Ask"}
              </button>
            </div>
          </form>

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
