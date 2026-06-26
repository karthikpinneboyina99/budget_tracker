"use client";
import { useState, useRef, useEffect, useCallback } from "react";
import { Upload, FileText, CheckCircle, XCircle, Loader2, AlertTriangle, Trash2, RefreshCw, CloudUpload, X } from "lucide-react";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const V1 = `${BASE}/api/v1`;
const ACCEPTED = ".pdf,.csv,.xlsx,.xls,.jpg,.jpeg,.png,.heic";
const ACCEPTED_EXTS = ["pdf","csv","xlsx","xls","jpg","jpeg","png","heic"];
const MAX_MB = 15;

type DocStatus = "pending" | "processing" | "done" | "failed" | "awaiting_confirmation";

interface Doc {
  id: number;
  original_filename: string;
  file_type: string;
  processing_status: DocStatus;
  error_message?: string | null;
  transaction_count?: number | null;
  page_count?: number | null;
}

interface UploadItem {
  key: number;
  file: File;
  state: "uploading" | "polling" | "done" | "failed" | "awaiting_confirmation";
  doc?: Doc;
  error?: string;
}

function fmt(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

let keyCounter = 0;

export default function UploadPage() {
  const [items, setItems] = useState<UploadItem[]>([]);
  const [pastDocs, setPastDocs] = useState<Doc[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const pollTimers = useRef<Map<number, ReturnType<typeof setInterval>>>(new Map());

  useEffect(() => {
    fetch(`${V1}/documents?limit=20`)
      .then((r) => r.json())
      .then((d) => setPastDocs(d.items ?? []))
      .catch(() => {});
    return () => { pollTimers.current.forEach((t) => clearInterval(t)); };
  }, []);

  const startPolling = useCallback((docId: number, itemKey: number) => {
    const timer = setInterval(async () => {
      try {
        const doc: Doc = await fetch(`${V1}/documents/${docId}`).then((r) => r.json());
        const terminal = ["done", "failed", "awaiting_confirmation"].includes(doc.processing_status);
        setItems((prev) => prev.map((item) =>
          item.key === itemKey
            ? { ...item, doc, state: terminal ? (doc.processing_status as UploadItem["state"]) : "polling" }
            : item
        ));
        if (terminal) {
          clearInterval(timer);
          pollTimers.current.delete(docId);
          fetch(`${V1}/documents?limit=20`).then((r) => r.json()).then((d) => setPastDocs(d.items ?? [])).catch(() => {});
        }
      } catch { /* keep polling */ }
    }, 2000);
    pollTimers.current.set(docId, timer);
  }, []);

  const uploadFiles = useCallback(async (files: File[]) => {
    const valid = files.filter((f) => {
      const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
      return f.size <= MAX_MB * 1024 * 1024 && ACCEPTED_EXTS.includes(ext);
    });
    if (!valid.length) return;

    const newItems: UploadItem[] = valid.map((f) => ({
      key: ++keyCounter,
      file: f,
      state: "uploading",
    }));
    setItems((prev) => [...prev, ...newItems]);

    for (const newItem of newItems) {
      try {
        const form = new FormData();
        form.append("file", newItem.file);
        const res = await fetch(`${V1}/documents/upload`, { method: "POST", body: form });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: "Upload failed" }));
          setItems((prev) => prev.map((item) =>
            item.key === newItem.key ? { ...item, state: "failed", error: err.detail } : item
          ));
          continue;
        }
        const doc: Doc = await res.json();
        const state: UploadItem["state"] =
          doc.processing_status === "awaiting_confirmation" ? "awaiting_confirmation"
          : doc.processing_status === "done" ? "done"
          : doc.processing_status === "failed" ? "failed"
          : "polling";
        setItems((prev) => prev.map((item) =>
          item.key === newItem.key ? { ...item, state, doc } : item
        ));
        if (state === "polling") startPolling(doc.id, newItem.key);
      } catch (e) {
        setItems((prev) => prev.map((item) =>
          item.key === newItem.key ? { ...item, state: "failed", error: String(e) } : item
        ));
      }
    }
  }, [startPolling]);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    uploadFiles(Array.from(e.dataTransfer.files));
  };

  const handleConfirm = async (item: UploadItem) => {
    if (!item.doc) return;
    setItems((prev) => prev.map((x) => x.key === item.key ? { ...x, state: "polling" } : x));
    const doc: Doc = await fetch(`${V1}/documents/${item.doc.id}/retry`, { method: "POST" }).then((r) => r.json());
    setItems((prev) => prev.map((x) => x.key === item.key ? { ...x, doc, state: "polling" } : x));
    startPolling(doc.id, item.key);
  };

  const removeItem = (key: number) => {
    setItems((prev) => prev.filter((item) => item.key !== key));
  };

  const hasActiveItems = items.length > 0;

  return (
    <div style={{ maxWidth: 700, position: "relative", zIndex: 1 }}>
      <p className="label-caps" style={{ marginBottom: 4, color: "var(--text-3)" }}>SpendLens</p>
      <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 28, letterSpacing: "-0.02em" }}>Upload</h1>

      {/* Drop zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        style={{
          border: `2px dashed ${dragging ? "var(--accent)" : "#1F2937"}`,
          borderRadius: 12, padding: "48px 24px", textAlign: "center", cursor: "pointer",
          background: dragging ? "rgba(139,92,246,0.06)" : "#111827",
          transition: "all 0.15s", marginBottom: 24,
        }}
        onMouseEnter={(e) => { if (!dragging) e.currentTarget.style.borderColor = "rgba(139,92,246,0.4)"; }}
        onMouseLeave={(e) => { if (!dragging) e.currentTarget.style.borderColor = "#1F2937"; }}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPTED}
          style={{ display: "none" }}
          onChange={(e) => {
            uploadFiles(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
        <div style={{
          width: 48, height: 48, borderRadius: 12, background: "rgba(139,92,246,0.1)",
          border: "1px solid rgba(139,92,246,0.25)", display: "flex", alignItems: "center",
          justifyContent: "center", margin: "0 auto 16px",
        }}>
          <CloudUpload size={22} color="var(--accent)" />
        </div>
        <p style={{ fontSize: 14, fontWeight: 600, marginBottom: 4 }}>Drop files here or click to browse</p>
        <p style={{ fontSize: 12, color: "var(--text-3)" }}>PDF, CSV, Excel, JPEG, PNG, HEIC · up to {MAX_MB} MB each · multiple files at once</p>
      </div>

      {/* Current session uploads — chips */}
      {hasActiveItems && (
        <div style={{ marginBottom: 28 }}>
          <p className="label-caps" style={{ marginBottom: 10 }}>Uploading</p>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {items.map((item) => (
              <div key={item.key} style={{
                display: "flex", alignItems: "flex-start", gap: 10,
                background: "#111827", border: "1px solid #1F2937", borderRadius: 10, padding: "12px 14px",
              }}>
                {/* Status icon */}
                <div style={{ marginTop: 1, flexShrink: 0 }}>
                  {item.state === "done" && <CheckCircle size={15} color="var(--green)" />}
                  {item.state === "failed" && <XCircle size={15} color="var(--red)" />}
                  {item.state === "awaiting_confirmation" && <AlertTriangle size={15} color="var(--amber)" />}
                  {(item.state === "uploading" || item.state === "polling") && (
                    <Loader2 size={15} color="var(--text-3)" className="animate-spin" />
                  )}
                </div>

                {/* File info */}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p style={{ fontSize: 13, fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", marginBottom: 3 }}>
                    {item.file.name}
                  </p>
                  {item.state === "uploading" && <p style={{ fontSize: 12, color: "var(--text-3)" }}>Uploading…</p>}
                  {item.state === "polling" && <p style={{ fontSize: 12, color: "var(--text-3)" }}>Processing…</p>}
                  {item.state === "done" && (
                    <p style={{ fontSize: 12, color: "var(--green)" }}>
                      {item.doc?.transaction_count ?? 0} transactions extracted
                    </p>
                  )}
                  {item.state === "failed" && (
                    <p style={{ fontSize: 12, color: "var(--red)" }}>{item.error ?? item.doc?.error_message ?? "Failed"}</p>
                  )}
                  {item.state === "awaiting_confirmation" && (
                    <div>
                      <p style={{ fontSize: 12, color: "var(--amber)", marginBottom: 6 }}>
                        Large scanned PDF ({item.doc?.page_count} pages) — confirm to process.
                      </p>
                      <button onClick={() => handleConfirm(item)} style={{
                        fontSize: 12, fontWeight: 500, padding: "3px 10px", borderRadius: 4,
                        background: "var(--amber-dim)", color: "var(--amber)",
                        border: "1px solid rgba(245,158,11,0.25)", cursor: "pointer",
                      }}>Process anyway</button>
                    </div>
                  )}
                </div>

                {/* Size + dismiss */}
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                  <span style={{ fontSize: 11, color: "var(--text-3)" }}>{fmt(item.file.size)}</span>
                  {(item.state === "done" || item.state === "failed") && (
                    <button
                      onClick={() => removeItem(item.key)}
                      style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-3)", padding: 2, display: "flex" }}
                      onMouseEnter={(e) => (e.currentTarget.style.color = "var(--text-1)")}
                      onMouseLeave={(e) => (e.currentTarget.style.color = "var(--text-3)")}
                    >
                      <X size={13} />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Past uploads */}
      {pastDocs.length > 0 && (
        <div style={{ marginBottom: 24 }}>
          <p className="label-caps" style={{ marginBottom: 8 }}>Past uploads</p>
          <div style={{ background: "#111827", border: "1px solid #1F2937", borderRadius: 10, overflow: "hidden" }}>
            {pastDocs.map((doc, idx) => (
              <div key={doc.id} style={{
                display: "flex", alignItems: "center", gap: 10, padding: "11px 16px",
                borderBottom: idx < pastDocs.length - 1 ? "1px solid #1F2937" : "none",
                transition: "background 0.1s",
              }}
                onMouseEnter={(e) => (e.currentTarget.style.background = "#1F2937")}
                onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
              >
                <FileText size={14} color="var(--text-3)" style={{ flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p style={{ fontSize: 13, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{doc.original_filename}</p>
                  <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 1 }}>
                    {doc.transaction_count != null ? `${doc.transaction_count} transactions · ` : ""}{doc.file_type.toUpperCase()}
                  </p>
                </div>
                <span className="badge" style={{
                  background: doc.processing_status === "done" ? "var(--green-dim)" : doc.processing_status === "failed" ? "var(--red-dim)" : "rgba(31,41,55,0.6)",
                  color: doc.processing_status === "done" ? "var(--green)" : doc.processing_status === "failed" ? "var(--red)" : "var(--text-3)",
                }}>
                  {doc.processing_status}
                </span>
                {doc.processing_status === "failed" && (
                  <button title="Retry" onClick={async () => {
                    await fetch(`${V1}/documents/${doc.id}/retry`, { method: "POST" });
                    fetch(`${V1}/documents?limit=20`).then((r) => r.json()).then((d) => setPastDocs(d.items ?? []));
                  }} style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-3)", padding: 4 }}>
                    <RefreshCw size={13} />
                  </button>
                )}
                <button title="Delete" onClick={async () => {
                  await fetch(`${V1}/documents/${doc.id}`, { method: "DELETE" }).catch(() => {});
                  setPastDocs((d) => d.filter((x) => x.id !== doc.id));
                }} style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-3)", padding: 4 }}>
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tips */}
      <div style={{ padding: "12px 16px", borderRadius: 8, background: "#1a2234", border: "1px solid #1F2937" }}>
        <p style={{ fontSize: 12, color: "var(--text-3)", lineHeight: 1.7 }}>
          <strong style={{ color: "var(--text-2)" }}>CSV / Excel</strong> — parsed instantly. &nbsp;
          <strong style={{ color: "var(--text-2)" }}>PDFs</strong> — digital bank statements work out of the box; scanned PDFs need{" "}
          <code style={{ fontSize: 11, background: "#111827", padding: "1px 5px", borderRadius: 3 }}>brew install tesseract</code>. &nbsp;
          <strong style={{ color: "var(--text-2)" }}>Images</strong> — same OCR requirement.
        </p>
      </div>
    </div>
  );
}
