"use client";
import { useCallback, useEffect, useRef, useState } from "react";
const COPIED_MS = 1600;
export function useCopy({
  text,
  onCopy,
}: {
  text?: string;
  onCopy?: () => void | Promise<void>;
}) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(false);
  const [copying, setCopying] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const copy = useCallback(async () => {
    setError(false);
    setCopying(true);
    try {
      if (onCopy) await onCopy();
      else if (text !== undefined && navigator.clipboard) {
        await navigator.clipboard.writeText(text);
      } else throw new Error("Clipboard unavailable");
    } catch {
      setError(true);
      return;
    } finally {
      setCopying(false);
    }
    setCopied(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(false), COPIED_MS);
  }, [onCopy, text]);
  return { copied, copy, error, copying };
}
