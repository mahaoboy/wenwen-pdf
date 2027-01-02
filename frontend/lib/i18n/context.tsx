"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { LOCALE_COOKIE, MESSAGES, type Locale, type MessageKey } from "./messages";

const CHINA_TIMEZONES = ["Asia/Shanghai", "Asia/Chongqing", "Asia/Harbin", "Asia/Urumqi"];

type Ctx = {
  locale: Locale;
  setLocale: (next: Locale) => void;
  t: (key: MessageKey) => string;
};

const I18nContext = createContext<Ctx | null>(null);

function writeCookie(locale: Locale) {
  document.cookie = `${LOCALE_COOKIE}=${locale}; path=/; max-age=31536000; SameSite=Lax`;
}

export function I18nProvider({
  initialLocale,
  hasUserChoice,
  children,
}: {
  initialLocale: Locale;
  hasUserChoice: boolean;
  children: React.ReactNode;
}) {
  const [locale, setLocaleState] = useState<Locale>(initialLocale);

  // 没手动选过、浏览器语言不是中文但时区在中国大陆 → 中文；写 cookie 让邮件语言一致
  useEffect(() => {
    if (hasUserChoice || initialLocale === "zh") return;
    if (CHINA_TIMEZONES.includes(Intl.DateTimeFormat().resolvedOptions().timeZone)) {
      writeCookie("zh");
      setLocaleState("zh");
    }
  }, [hasUserChoice, initialLocale]);

  useEffect(() => {
    document.documentElement.lang = locale === "zh" ? "zh-CN" : "en";
  }, [locale]);

  const setLocale = (next: Locale) => {
    writeCookie(next);
    setLocaleState(next);
  };
  const t = (key: MessageKey) => MESSAGES[locale][key];

  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>{children}</I18nContext.Provider>
  );
}

export function useI18n(): Ctx {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}
