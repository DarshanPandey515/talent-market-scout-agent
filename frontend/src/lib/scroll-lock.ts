"use client";
import { useEffect } from "react";
export interface ScrollLockOptions {
  fixed?: boolean;
}
let owners = 0;
let restore: (() => void) | null = null;
function apply({ fixed = false }: ScrollLockOptions) {
  const root = document.documentElement;
  const body = document.body;
  const scrollY = window.scrollY;
  const previous = {
    rootOverflow: root.style.overflow,
    overflow: body.style.overflow,
    position: body.style.position,
    top: body.style.top,
    left: body.style.left,
    right: body.style.right,
  };
  root.style.overflow = "hidden";
  body.style.overflow = "hidden";
  if (fixed) {
    body.style.position = "fixed";
    body.style.top = `-${scrollY}px`;
    body.style.left = "0";
    body.style.right = "0";
  }
  return () => {
    root.style.overflow = previous.rootOverflow;
    body.style.overflow = previous.overflow;
    if (!fixed) return;
    body.style.position = previous.position;
    body.style.top = previous.top;
    body.style.left = previous.left;
    body.style.right = previous.right;
    window.scrollTo(0, scrollY);
  };
}
export function lockScroll(options: ScrollLockOptions = {}) {
  if (owners++ === 0) restore = apply(options);
  let released = false;
  return () => {
    if (released) return;
    released = true;
    if (--owners === 0) {
      restore?.();
      restore = null;
    }
  };
}
export function useScrollLock(
  locked: boolean,
  { fixed = false }: ScrollLockOptions = {},
) {
  useEffect(() => {
    if (!locked) return;
    return lockScroll({ fixed });
  }, [locked, fixed]);
}
