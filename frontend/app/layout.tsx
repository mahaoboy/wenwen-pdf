import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n/context";
import { LOCALE_COOKIE, resolveLocale } from "@/lib/i18n/messages";

export const metadata: Metadata = {
  title: "文问 WenWen · 承包商合规与 PDF 问答",
  description: "分包商保险证明到期提醒，以及带原文引用的 PDF 问答。",
};

export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const { locale, hasUserChoice } = resolveLocale(
    (await cookies()).get(LOCALE_COOKIE)?.value,
    (await headers()).get("accept-language"),
  );
  return (
    <html lang={locale === "zh" ? "zh-CN" : "en"}>
      <body className="min-h-dvh bg-slate-50 font-sans text-slate-900 antialiased">
        <I18nProvider initialLocale={locale} hasUserChoice={hasUserChoice}>
          {children}
        </I18nProvider>
      </body>
    </html>
  );
}
