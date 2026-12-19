"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

type DocumentItem = {
  id: string;
  filename: string;
  media_type: string;
  created_at: string;
  chunk_count: number;
};

type Citation = {
  document_id: string;
  filename: string;
  chunk_index: number;
  text: string;
  score: number;
};

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
};

type Health = {
  status: string;
  database: string;
};

type UploadResult = {
  document_id: string;
  filename: string;
  chunk_count: number;
  status: string;
};

async function errorMessage(response: Response): Promise<string> {
  const body: unknown = await response.json().catch(() => null);
  if (
    typeof body === "object" &&
    body !== null &&
    "detail" in body &&
    typeof body.detail === "string"
  ) {
    return body.detail;
  }
  return `Request failed (${response.status}).`;
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/backend${path}`, init);
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  return (await response.json()) as T;
}

async function apiDelete(path: string): Promise<void> {
  const response = await fetch(`/backend${path}`, { method: "DELETE" });
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
  }).format(new Date(value));
}

export default function Home() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const chatEnd = useRef<HTMLDivElement>(null);

  async function refreshDocuments(): Promise<void> {
    const result = await apiRequest<DocumentItem[]>("/documents");
    setDocuments(result);
  }

  useEffect(() => {
    async function initialize(): Promise<void> {
      try {
        const [documentList, apiHealth] = await Promise.all([
          apiRequest<DocumentItem[]>("/documents"),
          apiRequest<Health>("/health"),
        ]);
        setDocuments(documentList);
        setHealth(apiHealth);
      } catch (requestError) {
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Could not connect to NexusAI.",
        );
      } finally {
        setLoading(false);
      }
    }

    void initialize();
  }, []);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  async function uploadDocument(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const form = event.currentTarget;
    const file = fileInput.current?.files?.[0];
    if (!file) {
      setError("Choose a text, Markdown, or PDF document first.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("This file exceeds the 10 MiB upload limit.");
      return;
    }

    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const result = await apiRequest<UploadResult>("/documents", {
        method: "POST",
        body: formData,
      });
      setNotice(`${result.filename} is ready with ${result.chunk_count} searchable chunk${result.chunk_count === 1 ? "" : "s"}.`);
      await refreshDocuments();
      form.reset();
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "The document could not be uploaded.",
      );
    } finally {
      setUploading(false);
    }
  }

  async function deleteDocument(document: DocumentItem): Promise<void> {
    setDeletingId(document.id);
    setError(null);
    setNotice(null);
    try {
      await apiDelete(`/documents/${document.id}`);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
      setNotice(`${document.filename} was removed.`);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "The document could not be removed.",
      );
    } finally {
      setDeletingId(null);
    }
  }

  async function sendQuestion(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const message = question.trim();
    if (!message || sending) {
      return;
    }

    setQuestion("");
    setError(null);
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", content: message },
    ]);
    setSending(true);
    try {
      const result = await apiRequest<{ answer: string; citations: Citation[] }>(
        "/research/chat",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message }),
        },
      );
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: result.answer,
          citations: result.citations,
        },
      ]);
    } catch (requestError) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content:
            requestError instanceof Error
              ? requestError.message
              : "The research request could not be completed.",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-[1440px] flex-col px-5 pb-10 pt-5 sm:px-8 lg:px-12">
      <header className="flex items-center justify-between border-b border-white/10 pb-5">
        <Link href="/" className="flex items-center gap-3" aria-label="NexusAI home">
          <span className="flex size-10 items-center justify-center rounded-xl bg-violet-400/15 text-lg font-bold text-violet-200 ring-1 ring-violet-300/20">
            N
          </span>
          <span>
            <span className="block text-base font-semibold tracking-tight">NexusAI</span>
            <span className="block text-xs text-slate-400">Research workspace</span>
          </span>
        </Link>
        <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-2 text-xs text-slate-300">
          <span
            className={`size-2 rounded-full ${health?.status === "ok" ? "bg-emerald-400" : "bg-amber-400"}`}
          />
          {health?.status === "ok" ? "Workspace online" : "Connecting"}
        </div>
      </header>

      <section className="grid flex-1 gap-7 py-8 lg:grid-cols-[minmax(280px,0.82fr)_minmax(0,1.5fr)] lg:gap-10 lg:py-12">
        <aside className="space-y-6">
          <div className="mb-8">
            <p className="mb-3 text-xs font-semibold uppercase tracking-[0.2em] text-violet-300">
              Your knowledge base
            </p>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
              Research, grounded in your sources.
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-6 text-slate-400">
              Add documents, ask focused questions, and get answers linked back
              to the passages that support them.
            </p>
          </div>

          <section className="rounded-2xl border border-white/10 bg-white/[0.035] p-5 shadow-xl shadow-black/10">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold">Add a document</h2>
                <p className="mt-1 text-xs text-slate-400">TXT, Markdown, or text-based PDF</p>
              </div>
              <span className="text-xl text-violet-300" aria-hidden="true">+</span>
            </div>
            <form onSubmit={uploadDocument} className="space-y-3">
              <input
                ref={fileInput}
                type="file"
                accept=".txt,.md,.pdf,text/plain,text/markdown,application/pdf"
                className="block w-full cursor-pointer rounded-xl border border-dashed border-white/15 bg-black/20 p-3 text-xs text-slate-400 file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-white/10 file:px-3 file:py-2 file:text-xs file:font-medium file:text-slate-200 hover:border-violet-300/40"
                aria-label="Choose a document to upload"
              />
              <button
                type="submit"
                disabled={uploading}
                className="flex w-full items-center justify-center rounded-xl bg-violet-300 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-violet-200 disabled:cursor-wait disabled:opacity-60"
              >
                {uploading ? "Indexing document…" : "Upload and index"}
              </button>
            </form>
            <p className="mt-3 text-[11px] leading-5 text-slate-500">
              Files are limited to 10 MiB. Scanned PDFs need OCR, which is not
              available yet.
            </p>
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/[0.035] p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Library</h2>
              <span className="rounded-full bg-white/[0.07] px-2.5 py-1 text-xs text-slate-300">
                {documents.length}
              </span>
            </div>
            {loading ? (
              <p className="py-5 text-center text-sm text-slate-500">Loading library…</p>
            ) : documents.length === 0 ? (
              <div className="rounded-xl border border-dashed border-white/10 px-4 py-8 text-center">
                <p className="text-sm text-slate-300">Your library is empty</p>
                <p className="mt-1 text-xs text-slate-500">Upload a document to get started.</p>
              </div>
            ) : (
              <ul className="space-y-2">
                {documents.map((document) => (
                  <li
                    key={document.id}
                    className="group flex items-start justify-between gap-3 rounded-xl border border-transparent bg-black/20 p-3 transition hover:border-white/10"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-200" title={document.filename}>
                        {document.filename}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        {document.chunk_count} chunks · {formatDate(document.created_at)}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void deleteDocument(document)}
                      disabled={deletingId === document.id}
                      aria-label={`Delete ${document.filename}`}
                      className="rounded-lg px-2 py-1 text-xs text-slate-500 transition hover:bg-rose-400/10 hover:text-rose-300 disabled:opacity-50"
                    >
                      {deletingId === document.id ? "…" : "Remove"}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>

        <section className="flex min-h-[620px] flex-col overflow-hidden rounded-2xl border border-white/10 bg-[var(--panel)] shadow-2xl shadow-black/20">
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-4 sm:px-6">
            <div>
              <h2 className="text-sm font-semibold">Research chat</h2>
              <p className="mt-1 text-xs text-slate-400">
                Answers include source passages from your library
              </p>
            </div>
            <span className="rounded-full border border-emerald-300/15 bg-emerald-300/[0.07] px-2.5 py-1 text-[11px] text-emerald-200">
              Citations on
            </span>
          </div>

          <div className="flex flex-1 flex-col gap-5 overflow-y-auto p-5 sm:p-6" aria-live="polite">
            {messages.length === 0 ? (
              <div className="m-auto max-w-md text-center">
                <div className="mx-auto mb-4 flex size-12 items-center justify-center rounded-2xl bg-violet-300/10 text-xl text-violet-200">
                  ✦
                </div>
                <h3 className="text-lg font-medium">What are you researching?</h3>
                <p className="mt-2 text-sm leading-6 text-slate-400">
                  Ask a question about your documents. NexusAI will retrieve
                  relevant passages and verify its answer against them.
                </p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {["Summarize the key themes", "Compare the main findings"].map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => setQuestion(suggestion)}
                      className="rounded-full border border-white/10 px-3 py-2 text-xs text-slate-300 transition hover:border-violet-300/30 hover:text-white"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((message) => (
                <article
                  key={message.id}
                  className={`max-w-[92%] rounded-2xl px-4 py-3 ${message.role === "user" ? "ml-auto bg-violet-300 text-slate-950" : "border border-white/10 bg-white/[0.045] text-slate-200"}`}
                >
                  <p className={`mb-1.5 text-[10px] font-semibold uppercase tracking-[0.15em] ${message.role === "user" ? "text-violet-950/60" : "text-violet-200"}`}>
                    {message.role === "user" ? "You" : "NexusAI"}
                  </p>
                  <p className="whitespace-pre-wrap text-sm leading-6">{message.content}</p>
                  {message.citations && message.citations.length > 0 && (
                    <details className="mt-4 border-t border-white/10 pt-3">
                      <summary className="cursor-pointer text-xs font-medium text-violet-200">
                        Sources ({message.citations.length})
                      </summary>
                      <ul className="mt-3 space-y-3">
                        {message.citations.map((citation) => (
                          <li
                            key={`${citation.document_id}-${citation.chunk_index}`}
                            className="rounded-lg bg-black/20 p-3"
                          >
                            <p className="text-xs font-medium text-slate-200">
                              {citation.filename} · passage {citation.chunk_index + 1}
                            </p>
                            <p className="mt-1.5 text-xs leading-5 text-slate-400">{citation.text}</p>
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </article>
              ))
            )}
            {sending && (
              <div className="max-w-[92%] rounded-2xl border border-white/10 bg-white/[0.045] px-4 py-3 text-sm text-slate-400">
                Planning research and checking sources…
              </div>
            )}
            <div ref={chatEnd} />
          </div>

          <form onSubmit={sendQuestion} className="border-t border-white/10 p-4 sm:p-5">
            {error && (
              <p role="alert" className="mb-3 rounded-lg border border-rose-300/15 bg-rose-300/[0.06] px-3 py-2 text-xs text-rose-200">
                {error}
              </p>
            )}
            {notice && (
              <p role="status" className="mb-3 rounded-lg border border-emerald-300/15 bg-emerald-300/[0.06] px-3 py-2 text-xs text-emerald-200">
                {notice}
              </p>
            )}
            {!health && !loading && (
              <p className="mb-3 text-xs text-amber-200">
                The API connection is unavailable. Check that the services are running.
              </p>
            )}
            <div className="flex items-end gap-3 rounded-xl border border-white/10 bg-black/25 p-2 focus-within:border-violet-300/40">
              <label className="sr-only" htmlFor="research-question">Your research question</label>
              <textarea
                id="research-question"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask a question about your documents…"
                rows={2}
                maxLength={4000}
                className="max-h-36 min-h-12 flex-1 resize-y bg-transparent px-2 py-2 text-sm text-slate-100 outline-none placeholder:text-slate-500"
              />
              <button
                type="submit"
                disabled={sending || !question.trim()}
                aria-label="Send research question"
                className="mb-1 flex size-10 shrink-0 items-center justify-center rounded-lg bg-violet-300 text-lg font-semibold text-slate-950 transition hover:bg-violet-200 disabled:cursor-not-allowed disabled:opacity-40"
              >
                ↑
              </button>
            </div>
            <p className="mt-2 text-center text-[10px] text-slate-500">
              Responses are grounded in retrieved passages. Verify important claims against the cited source.
            </p>
          </form>
        </section>
      </section>
      <footer className="border-t border-white/10 pt-4 text-center text-[11px] text-slate-600">
        NexusAI · Private document research workspace
      </footer>
    </main>
  );
}
