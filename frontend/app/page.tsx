"use client";

import Link from "next/link";
import { Brand } from "@/components/Brand";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { useI18n } from "@/lib/i18n/context";

const GITHUB_URL = "https://github.com/mahaoboy/wenwen-pdf";

export default function HomePage() {
  const { t } = useI18n();
  const steps = [
    [t("home.step1.title"), t("home.step1.body")],
    [t("home.step2.title"), t("home.step2.body")],
    [t("home.step3.title"), t("home.step3.body")],
  ];

  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-5 sm:px-6">
        <Brand href="/" />
        <LanguageSwitch />
      </header>

      <main className="mx-auto max-w-5xl px-4 pb-16 sm:px-6">
        <section className="pb-14 pt-10 sm:pt-20">
          <p className="inline-flex rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-500">
            {t("home.badge")}
          </p>
          <h1 className="mt-6 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
            {t("home.title")}
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-slate-600">{t("home.lead")}</p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/docs"
              className="rounded-xl bg-accent px-5 py-3 text-sm font-medium text-white transition hover:bg-accent-deep"
            >
              {t("home.cta")}
            </Link>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="px-4 py-3 text-sm font-medium text-slate-500 hover:text-accent"
            >
              {t("home.source")} →
            </a>
          </div>
        </section>

        <ol className="grid gap-4 sm:grid-cols-3">
          {steps.map(([title, body], i) => (
            <li key={i} className="rounded-2xl border border-slate-200 bg-white p-6">
              <span className="grid size-8 place-items-center rounded-full bg-accent-wash font-semibold text-accent">
                {i + 1}
              </span>
              <h2 className="mt-4 font-semibold">{title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{body}</p>
            </li>
          ))}
        </ol>

        <section className="mt-10 rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
          <h2 className="text-lg font-semibold">{t("home.trust.title")}</h2>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-600">{t("home.trust.body")}</p>
        </section>
      </main>
    </div>
  );
}
