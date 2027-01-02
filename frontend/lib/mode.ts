"use client";

import { useCallback, useEffect, useState } from "react";

export type AppMode = "pdf" | "compliance";

const MODE_KEY = "wenwen_mode";

function readMode(): AppMode {
  if (typeof window === "undefined") return "compliance";
  // 默认合规模式；手动选过 PDF 问答的用户保持原选择
  return window.localStorage.getItem(MODE_KEY) === "pdf" ? "pdf" : "compliance";
}

/** 记住用户上次使用的模式；首屏先按 pdf 渲染，挂载后再读取，避免 SSR 水合不一致。 */
export function useAppMode(): [AppMode, (mode: AppMode) => void] {
  const [mode, setModeState] = useState<AppMode>("compliance");

  useEffect(() => {
    setModeState(readMode());
  }, []);

  const setMode = useCallback((next: AppMode) => {
    window.localStorage.setItem(MODE_KEY, next);
    setModeState(next);
  }, []);

  return [mode, setMode];
}
