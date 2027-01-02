/** 词条。中文为基准，英文必须包含相同的键（类型检查强制）。 */
export const zh = {
  "lang.switch": "EN",
  "lang.label": "Switch to English",
  "home.badge": "面向美国小型总包商",
  "home.title": "分包商的保险证明，不再靠人追",
  "home.lead": "上传保险证明 PDF，系统读出到期日；到期前 30、14、7 天自动提醒分包商，并给你留一份副本。",
  "home.cta": "开始使用",
  "home.source": "查看源码（含 PDF 问答）",
  "home.step1.title": "添加分包商",
  "home.step1.body": "填写公司名、联系邮箱和工种。",
  "home.step2.title": "上传并确认",
  "home.step2.body": "读出保险公司、保单号和到期日，你核对无误后再确认。",
  "home.step3.title": "自动提醒",
  "home.step3.body": "到期前 30、14、7 天和过期后，各发一次提醒给分包商。",
  "home.trust.title": "你确认之后才生效",
  "home.trust.body": "我们只做日期跟踪，不核实保险真伪。未确认的证件不会计为有效，也不会发出提醒。本工具不构成法律或保险建议。",
} as const;

export type MessageKey = keyof typeof zh;

export const en: Record<MessageKey, string> = {
  "lang.switch": "中文",
  "lang.label": "切换到中文",
  "home.badge": "Built for small US general contractors",
  "home.title": "Never chase a subcontractor's insurance certificate again.",
  "home.lead": "Upload a certificate of insurance. We read the expiry date, remind the subcontractor 30, 14 and 7 days before it lapses, and keep you copied.",
  "home.cta": "Get started",
  "home.source": "View source (includes PDF Q&A)",
  "home.step1.title": "Add a subcontractor",
  "home.step1.body": "Enter the company name, contact email and trade.",
  "home.step2.title": "Upload and confirm",
  "home.step2.body": "We read the insurer, policy number and expiry date. You check them, then confirm.",
  "home.step3.title": "Automatic reminders",
  "home.step3.body": "One reminder each at 30, 14 and 7 days before expiry, and once after it lapses.",
  "home.trust.title": "Nothing takes effect until you confirm",
  "home.trust.body": "We track dates. We do not verify coverage. Unconfirmed certificates are not counted as valid and send no reminders. This tool is not legal or insurance advice.",
};

export const MESSAGES = { zh, en } as const;
export type Locale = keyof typeof MESSAGES;
export const LOCALE_COOKIE = "locale";

/** 服务端判断（不查 IP）：用户选过的 cookie → 浏览器首选语言 zh-* → 英文。时区在客户端补充。 */
export function resolveLocale(
  cookieValue: string | undefined,
  acceptLanguage: string | null,
): { locale: Locale; hasUserChoice: boolean } {
  if (cookieValue === "zh" || cookieValue === "en") {
    return { locale: cookieValue, hasUserChoice: true };
  }
  const primary = (acceptLanguage ?? "").split(",")[0].trim().toLowerCase();
  return { locale: primary.startsWith("zh") ? "zh" : "en", hasUserChoice: false };
}
