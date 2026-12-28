import { useState } from "react";
import { ExternalLink, ArrowUpRight } from "lucide-react";
import { api, type Context } from "./api";
type Result = {
  answer: string;
  abstained: boolean;
  sources: {
    url: string;
    section: string;
    form: string;
    period: string;
    company: string;
    metric: string;
  }[];
};
export default function Experience({ run }: Context) {
  const presets: string[] = run.extra.example_questions;
  const [question, edit] = useState(presets[0]),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [reply, set] = useState<Result>();
  function change(q: string) {
    edit(q);
    set(undefined);
    fail("");
  }
  async function ask() {
    wait(true);
    fail("");
    try {
      set(
        await api<Result>("ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, company: run.params.company }),
        }),
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <section className="panel feature">
      <div className="sectionhead">
        <div>
          <div className="eyebrow">Item 8 · financial statements</div>
          <h2>Ask about {run.params.company}</h2>
        </div>
        <span className="sm">Company filings</span>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <label>
          Your question
          <textarea
            disabled={busy}
            rows={2}
            maxLength={320}
            value={question}
            onChange={(e) => change(e.target.value)}
          />
        </label>
        <div className="rail">
          <div className="seg">
            {presets.slice(0, 4).map((q, i) => (
              <button
                type="button"
                disabled={busy}
                key={i}
                aria-pressed={question === q}
                onClick={() => change(q)}
                title={q}
              >
                Example {i + 1}
              </button>
            ))}
          </div>
          <button className="primary" disabled={busy || !question.trim()}>
            {busy ? "Looking up…" : "Ask"}
            <ArrowUpRight />
          </button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {reply ? (
        <div className="resultbox" data-testid="answer" aria-live="polite">
          <h3>
            {reply.abstained ? "Insufficient evidence" : "From the sources"}
          </h3>
          <p>{reply.answer}</p>
          {reply.sources.map((s, i) => (
            <details key={i} open={i === 0}>
              <summary>
                {s.company} · {s.form} · {s.period} · {s.metric}
              </summary>
              <p>{s.section}</p>
              <a target="_blank" href={s.url} rel="noreferrer">
                Open filing <ExternalLink size={13} />
              </a>
            </details>
          ))}
        </div>
      ) : (
        <small className="hint">
          Questions use the selected company and its complete filing history.
          The chart below follows the selected measure and years.
        </small>
      )}
    </section>
  );
}
