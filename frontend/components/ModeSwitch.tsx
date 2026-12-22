import type { AppMode } from "@/lib/mode";

const OPTIONS: { value: AppMode; label: string }[] = [
  { value: "pdf", label: "PDF 问答" },
  { value: "compliance", label: "Contractor Compliance" },
];

export function ModeSwitch({
  mode,
  onChange,
}: {
  mode: AppMode;
  onChange: (mode: AppMode) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="模式 / Mode"
      className="inline-flex rounded-xl bg-slate-100 p-1 text-sm"
    >
      {OPTIONS.map((opt) => (
        <button
          key={opt.value}
          type="button"
          role="tab"
          aria-selected={mode === opt.value}
          onClick={() => onChange(opt.value)}
          className={`rounded-lg px-3 py-1.5 font-medium transition ${
            mode === opt.value
              ? "bg-white text-slate-900 shadow-sm"
              : "text-slate-500 hover:text-slate-700"
          }`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
