"use client";

// components/SurveyBox.tsx — 任意の利用者アンケート（docs/measurement-plan.md §3-4・§3-6）。/{県}/** の全ページの下（app/[pref]/layout.tsx）。
// - 押したときだけ開く（画面を覆うポップアップにしない）。答えなくても閲覧は変わらない（線4）。
// - 選択式3問・自由記述なし（線3）。送るのは選んだ番号と、このページの都道府県コードだけ（日付はサーバーが付ける）。
// - Cloudflare Turnstile は枠を開いたときにはじめて読み込む（答えない人の情報を Cloudflare に送らない）。
//   確認はサーバー側（worker/index.ts の Siteverify）。事前クリアランスは使わない。
// - ブラウザに何も保存しない。送った後に「答えた」印も残さない。

import { useEffect, useRef, useState } from "react";
import Link from "@/components/SiteLink";

export interface SurveyMsgs {
  title: string;
  lead: string;
  open: string;
  close: string;
  /** 画面に出す順。key は送る項目（D1 の列 q1＝立場・q2＝目的・q3＝役立ち） */
  questions: { key: "q1" | "q2" | "q3"; label: string; options: string[] }[];
  note1: string;
  noteLink: string;
  note2: string;
  verify: string;
  send: string;
  sending: string;
  thanks: string;
  failed: string;
}

declare global {
  interface Window {
    turnstile?: {
      render(el: HTMLElement, opts: Record<string, unknown>): string;
      reset(id?: string): void;
      remove(id?: string): void;
    };
  }
}

const TURNSTILE_SRC = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";

function loadTurnstile(): Promise<void> {
  if (window.turnstile) return Promise.resolve();
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${TURNSTILE_SRC}"]`);
  return new Promise((resolve, reject) => {
    const s = existing ?? document.createElement("script");
    s.addEventListener("load", () => resolve());
    s.addEventListener("error", () => reject(new Error("turnstile")));
    if (!existing) {
      s.src = TURNSTILE_SRC;
      s.async = true;
      document.head.appendChild(s);
    }
  });
}

type State = "closed" | "open" | "sending" | "done" | "failed";

export function SurveyBox({ prefCode, sitekey, mode, lang, msgs }: { prefCode: string; sitekey: string; mode: "send" | "log"; lang: string; msgs: SurveyMsgs }) {
  const [state, setState] = useState<State>("closed");
  const [answers, setAnswers] = useState<Record<"q1" | "q2" | "q3", number | null>>({ q1: null, q2: null, q3: null });
  const [token, setToken] = useState("");
  const [loadError, setLoadError] = useState(false);
  const widgetEl = useRef<HTMLDivElement>(null);
  const widgetId = useRef<string | null>(null);
  const isOpen = state === "open" || state === "sending" || state === "failed";

  // 枠を開いたときだけ Turnstile を読み込む
  useEffect(() => {
    if (!isOpen || widgetId.current !== null) return;
    let cancelled = false;
    loadTurnstile()
      .then(() => {
        if (cancelled || !widgetEl.current || !window.turnstile) return;
        widgetId.current = window.turnstile.render(widgetEl.current, {
          sitekey,
          language: lang,
          appearance: "interaction-only",
          callback: (t: string) => setToken(t),
          "expired-callback": () => setToken(""),
          "error-callback": () => setToken(""),
        });
      })
      .catch(() => !cancelled && setLoadError(true));
    return () => {
      cancelled = true;
    };
  }, [isOpen, sitekey, lang]);

  const closeBox = () => {
    if (widgetId.current !== null) window.turnstile?.remove(widgetId.current);
    widgetId.current = null;
    setToken("");
    setState("closed");
  };

  const submit = async () => {
    setState("sending");
    const body = JSON.stringify({ pref: prefCode, q1: answers.q1, q2: answers.q2, q3: answers.q3, token });
    let ok = false;
    if (mode === "log") {
      console.debug("[survey]", body);
      ok = true;
    } else {
      try {
        const r = await fetch("/api/survey", { method: "POST", body, headers: { "Content-Type": "application/json" } });
        ok = r.status === 204;
      } catch {
        ok = false;
      }
    }
    if (ok) {
      if (widgetId.current !== null) window.turnstile?.remove(widgetId.current);
      widgetId.current = null;
      setState("done");
    } else {
      // トークンは1回しか使えない。取り直す
      setToken("");
      if (widgetId.current !== null) window.turnstile?.reset(widgetId.current);
      setState("failed");
    }
  };

  const answered = Object.values(answers).some((a) => a !== null);

  return (
    <section className="ui" aria-labelledby="survey-title">
      <div className="ui-wrap ui-survey">
        <h2 id="survey-title">{msgs.title}</h2>
        {state === "done" ? (
          <p role="status">{msgs.thanks}</p>
        ) : !isOpen ? (
          <>
            <p className="ui-small">{msgs.lead}</p>
            <button type="button" className="ui-mc-btn" onClick={() => setState("open")}>{msgs.open}</button>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (answered && token && state !== "sending") void submit();
            }}
          >
            {msgs.questions.map((q) => (
              <fieldset key={q.key}>
                <legend>{q.label}</legend>
                {q.options.map((o, oi) => (
                  <label key={oi}>
                    <input
                      type="radio"
                      name={`survey-${q.key}`}
                      value={oi + 1}
                      checked={answers[q.key] === oi + 1}
                      onChange={() => setAnswers((a) => ({ ...a, [q.key]: oi + 1 }))}
                    />
                    {o}
                  </label>
                ))}
              </fieldset>
            ))}
            <p className="ui-small">
              {msgs.note1}
              <Link href="/about#privacy">{msgs.noteLink}</Link>
              {msgs.note2}
            </p>
            <div ref={widgetEl} />
            {!token && !loadError && <p className="ui-small" role="status">{msgs.verify}</p>}
            {(state === "failed" || loadError) && <p role="alert">{msgs.failed}</p>}
            <div className="ui-survey-actions">
              <button type="submit" className="ui-mc-btn" disabled={!answered || !token || state === "sending"}>
                {state === "sending" ? msgs.sending : msgs.send}
              </button>
              <button type="button" className="ui-mc-btn" onClick={closeBox}>{msgs.close}</button>
            </div>
          </form>
        )}
      </div>
    </section>
  );
}
