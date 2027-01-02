"use client";

import { useI18n } from "@/lib/i18n/context";

export function LanguageSwitch() {
  const { locale, setLocale, t } = useI18n();
  return (
    <button
      type="button"
      onClick={() => setLocale(locale === "zh" ? "en" : "zh")}
      aria-label={t("lang.label")}
      className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-600 transition hover:border-accent hover:text-accent"
    >
      {t("lang.switch")}
    </button>
  );
}
