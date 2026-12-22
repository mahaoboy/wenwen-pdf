"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type {
  CertificateItem,
  CertificatePatch,
  CertStatus,
  ComplianceDashboard,
  SubcontractorItem,
} from "@/lib/types";

const STATUS_STYLE: Record<string, { label: string; className: string }> = {
  valid: { label: "Valid", className: "bg-emerald-50 text-emerald-700" },
  expiring: { label: "Expiring soon", className: "bg-amber-50 text-amber-700" },
  expired: { label: "Expired", className: "bg-rose-50 text-rose-700" },
  needs_review: { label: "Needs review", className: "bg-slate-100 text-slate-600" },
  no_certificate: { label: "No certificate", className: "bg-slate-100 text-slate-500" },
};

function StatusPill({ status }: { status: CertStatus | "no_certificate" | string }) {
  const item = STATUS_STYLE[status] ?? STATUS_STYLE.needs_review;
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-1 text-xs font-medium ${item.className}`}
    >
      {item.label}
    </span>
  );
}

function daysText(c: CertificateItem): string {
  if (c.days_left === null) return "";
  if (c.days_left < 0) return `${Math.abs(c.days_left)} days ago`;
  if (c.days_left === 0) return "today";
  return `in ${c.days_left} days`;
}

const inputClass =
  "w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800 outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/15";

function CertificateRow({
  cert,
  onChanged,
  onError,
}: {
  cert: CertificateItem;
  onChanged: () => void;
  onError: (msg: string) => void;
}) {
  const [open, setOpen] = useState(!cert.confirmed);
  const [draft, setDraft] = useState<CertificatePatch>({});
  const [busy, setBusy] = useState(false);

  const value = <K extends keyof CertificatePatch>(key: K): string => {
    const edited = draft[key];
    if (edited !== undefined) return (edited as string | null) ?? "";
    return ((cert[key as keyof CertificateItem] as string | null) ?? "") as string;
  };

  async function save(confirm: boolean) {
    setBusy(true);
    try {
      const patch: CertificatePatch = { ...draft };
      if (confirm) patch.confirmed = true;
      await api.updateCertificate(cert.id, patch);
      setDraft({});
      if (confirm) setOpen(false);
      onChanged();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Could not save changes");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm(`Delete ${cert.filename}? The file will be removed.`)) return;
    setBusy(true);
    try {
      await api.deleteCertificate(cert.id);
      onChanged();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Could not delete");
      setBusy(false);
    }
  }

  const extracting = cert.extract_status === "extracting" || cert.extract_status === "pending";
  const dirty = Object.keys(draft).length > 0;

  return (
    <li className="px-4 py-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-slate-800">
            {cert.subcontractor_name} <span className="text-slate-400">·</span>{" "}
            <span className="font-normal text-slate-500">{cert.filename}</span>
          </p>
          <p className="mt-0.5 text-xs text-slate-500">
            {extracting
              ? "Reading certificate…"
              : cert.extract_status === "error"
                ? "Could not read this PDF (scanned image?). Enter the dates manually."
                : cert.expiry_date
                  ? `Expires ${cert.expiry_date} (${daysText(cert)})`
                  : "No expiry date found. Please enter it."}
          </p>
        </div>
        {!extracting && <StatusPill status={cert.status} />}
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="rounded-lg px-2.5 py-1.5 text-xs text-slate-500 transition hover:bg-slate-100"
        >
          {open ? "Hide" : cert.confirmed ? "Details" : "Review"}
        </button>
        <button
          type="button"
          onClick={() => void remove()}
          disabled={busy}
          className="rounded-lg px-2.5 py-1.5 text-xs text-slate-400 transition hover:bg-rose-50 hover:text-rose-500 disabled:opacity-50"
        >
          Delete
        </button>
      </div>

      {open && !extracting && (
        <div className="mt-3 rounded-xl bg-slate-50 p-4">
          {!cert.confirmed && (
            <p className="mb-3 text-xs text-slate-500">
              {cert.extract_method === "llm"
                ? "Fields were read by AI."
                : "Fields were read automatically and may be incomplete."}{" "}
              Check them against the PDF, then confirm. Reminders only start after you
              confirm.
            </p>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-xs text-slate-500">
              Insurer
              <input
                className={inputClass}
                value={value("insurer")}
                onChange={(e) => setDraft({ ...draft, insurer: e.target.value })}
              />
            </label>
            <label className="text-xs text-slate-500">
              Policy number
              <input
                className={inputClass}
                value={value("policy_number")}
                onChange={(e) => setDraft({ ...draft, policy_number: e.target.value })}
              />
            </label>
            <label className="text-xs text-slate-500">
              Coverage type
              <input
                className={inputClass}
                value={value("coverage_type")}
                onChange={(e) => setDraft({ ...draft, coverage_type: e.target.value })}
              />
            </label>
            <label className="text-xs text-slate-500">
              Coverage amount
              <input
                className={inputClass}
                value={value("coverage_amount")}
                onChange={(e) => setDraft({ ...draft, coverage_amount: e.target.value })}
              />
            </label>
            <label className="text-xs text-slate-500">
              Effective date
              <input
                type="date"
                className={inputClass}
                value={value("effective_date")}
                onChange={(e) =>
                  setDraft({ ...draft, effective_date: e.target.value || null })
                }
              />
            </label>
            <label className="text-xs text-slate-500">
              Expiry date
              <input
                type="date"
                className={inputClass}
                value={value("expiry_date")}
                onChange={(e) =>
                  setDraft({ ...draft, expiry_date: e.target.value || null })
                }
              />
            </label>
          </div>

          {cert.candidate_dates.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              Dates found in the PDF:
              {cert.candidate_dates.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDraft({ ...draft, expiry_date: d })}
                  className="rounded-md border border-slate-200 bg-white px-2 py-1 text-slate-600 transition hover:border-accent hover:text-accent"
                  title="Use as expiry date"
                >
                  {d}
                </button>
              ))}
            </div>
          )}

          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy || !(value("expiry_date") || cert.expiry_date)}
              onClick={() => void save(true)}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition hover:bg-accent-deep disabled:opacity-50"
            >
              {cert.confirmed ? "Save and keep confirmed" : "Confirm"}
            </button>
            {dirty && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void save(false)}
                className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm text-slate-600 transition hover:bg-slate-100 disabled:opacity-50"
              >
                Save draft
              </button>
            )}
          </div>
        </div>
      )}
    </li>
  );
}

export function ComplianceView() {
  const [dashboard, setDashboard] = useState<ComplianceDashboard | null>(null);
  const [subs, setSubs] = useState<SubcontractorItem[]>([]);
  const [certs, setCerts] = useState<CertificateItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [trade, setTrade] = useState("");
  const [uploadingFor, setUploadingFor] = useState<number | null>(null);
  const uploadTarget = useRef<number | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const [d, s, c] = await Promise.all([
        api.getComplianceDashboard(),
        api.listSubcontractors(),
        api.listCertificates(),
      ]);
      setDashboard(d);
      setSubs(s);
      setCerts(c);
      setError("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load compliance data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // 有证件还在提取时轮询
  const hasExtracting = certs.some(
    (c) => c.extract_status === "extracting" || c.extract_status === "pending",
  );
  useEffect(() => {
    if (!hasExtracting) return;
    const t = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(t);
  }, [hasExtracting, load]);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await api.createSubcontractor({
        name: name.trim(),
        contact_email: email.trim(),
        trade: trade.trim(),
      });
      setName("");
      setEmail("");
      setTrade("");
      setNotice("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add subcontractor");
    }
  }

  async function handleDeleteSub(sub: SubcontractorItem) {
    const msg =
      sub.certificate_count > 0
        ? `Delete ${sub.name} and its ${sub.certificate_count} certificate(s)?`
        : `Delete ${sub.name}?`;
    if (!window.confirm(msg)) return;
    try {
      await api.deleteSubcontractor(sub.id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete");
    }
  }

  function pickFile(subId: number) {
    uploadTarget.current = subId;
    fileInput.current?.click();
  }

  async function handleFile(file: File | undefined) {
    const subId = uploadTarget.current;
    if (!file || subId === null) return;
    setUploadingFor(subId);
    try {
      await api.uploadCertificate(subId, file);
      setNotice("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed");
    } finally {
      setUploadingFor(null);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function handleRemind() {
    try {
      const r = await api.runReminders();
      const parts = [`${r.sent} reminder(s) sent`];
      if (r.skipped_no_email > 0)
        parts.push(`${r.skipped_no_email} skipped (no subcontractor email)`);
      if (r.failed > 0) parts.push(`${r.failed} failed to send`);
      setNotice(parts.join(", ") + ".");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run reminders");
    }
  }

  const cards: { key: keyof ComplianceDashboard; label: string; tone: string }[] = [
    { key: "valid", label: "Valid", tone: "text-emerald-700" },
    { key: "expiring", label: "Expiring in 30 days", tone: "text-amber-700" },
    { key: "expired", label: "Expired", tone: "text-rose-700" },
    { key: "needs_review", label: "Needs review", tone: "text-slate-600" },
  ];

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Subcontractor compliance
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Upload certificates of insurance, confirm the expiry dates, and we remind
            your subcontractors before they lapse.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRemind()}
          className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
        >
          Send due reminders now
        </button>
      </div>

      {error && (
        <p className="mt-4 rounded-lg bg-rose-50 px-4 py-3 text-sm text-rose-600">
          {error}
        </p>
      )}
      {notice && (
        <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {notice}
        </p>
      )}

      <section className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {cards.map((c) => (
          <div key={c.key} className="rounded-xl border border-slate-200 bg-white p-4">
            <p className={`text-2xl font-semibold ${c.tone}`}>
              {dashboard ? (dashboard[c.key] as number) : "–"}
            </p>
            <p className="mt-1 text-xs text-slate-500">{c.label}</p>
          </div>
        ))}
      </section>

      {dashboard && dashboard.attention.length > 0 && (
        <section className="mt-6 rounded-xl border border-amber-200 bg-amber-50/50 p-4">
          <h2 className="text-sm font-semibold text-slate-800">Needs attention</h2>
          <ul className="mt-2 space-y-1.5 text-sm text-slate-700">
            {dashboard.attention.map((c) => (
              <li key={c.id} className="flex items-center gap-2">
                <StatusPill status={c.status} />
                <span className="font-medium">{c.subcontractor_name}</span>
                <span className="text-slate-500">
                  {c.expiry_date} ({daysText(c)})
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-8">
        <h2 className="text-lg font-semibold text-slate-900">Subcontractors</h2>
        <form
          onSubmit={(e) => void handleAdd(e)}
          className="mt-3 grid gap-2 sm:grid-cols-[2fr_2fr_1fr_auto]"
        >
          <input
            className={inputClass}
            placeholder="Company name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <input
            className={inputClass}
            type="email"
            placeholder="Contact email (for reminders)"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <input
            className={inputClass}
            placeholder="Trade"
            value={trade}
            onChange={(e) => setTrade(e.target.value)}
          />
          <button
            type="submit"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700"
          >
            Add
          </button>
        </form>

        <input
          ref={fileInput}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          onChange={(e) => void handleFile(e.target.files?.[0])}
        />

        <ul className="mt-4 divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
          {loading && <li className="px-4 py-6 text-sm text-slate-400">Loading…</li>}
          {!loading && subs.length === 0 && (
            <li className="px-4 py-6 text-sm text-slate-400">
              No subcontractors yet. Add your first one above.
            </li>
          )}
          {subs.map((s) => (
            <li key={s.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-800">
                  {s.name}
                  {s.trade && <span className="ml-2 font-normal text-slate-400">{s.trade}</span>}
                </p>
                <p className="text-xs text-slate-500">
                  {s.contact_email || "No email: reminders can't be sent"}
                  <span className="mx-1.5 text-slate-300">·</span>
                  {s.certificate_count} certificate(s)
                </p>
              </div>
              <StatusPill status={s.worst_status} />
              <button
                type="button"
                onClick={() => pickFile(s.id)}
                disabled={uploadingFor === s.id}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
              >
                {uploadingFor === s.id ? "Uploading…" : "Upload certificate"}
              </button>
              <button
                type="button"
                onClick={() => void handleDeleteSub(s)}
                className="rounded-lg px-2.5 py-1.5 text-xs text-slate-400 transition hover:bg-rose-50 hover:text-rose-500"
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-8">
        <h2 className="text-lg font-semibold text-slate-900">Certificates</h2>
        <ul className="mt-3 divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
          {!loading && certs.length === 0 && (
            <li className="px-4 py-6 text-sm text-slate-400">
              Upload a certificate of insurance (PDF) from a subcontractor above.
            </li>
          )}
          {certs.map((c) => (
            <CertificateRow
              key={`${c.id}-${c.extract_status}-${c.confirmed}`}
              cert={c}
              onChanged={() => void load()}
              onError={setError}
            />
          ))}
        </ul>
        <p className="mt-3 text-xs text-slate-400">
          This tool tracks dates and sends reminders. It does not verify coverage and is
          not legal or insurance advice.
        </p>
      </section>
    </main>
  );
}
