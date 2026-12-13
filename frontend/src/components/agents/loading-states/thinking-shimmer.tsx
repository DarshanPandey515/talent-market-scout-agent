"use client";
import type { ReactNode } from "react";
import { TextShimmer } from "@/components/motion/text-shimmer";
import { useMessages } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { type LoadingStatesMessages, loadingStatesMessages } from "./messages";
export interface ThinkingShimmerProps {
  children?: ReactNode;
  duration?: number;
  labels?: Partial<LoadingStatesMessages>;
  className?: string;
}
export function ThinkingShimmer({
  children,
  duration = 1.8,
  labels,
  className,
}: ThinkingShimmerProps) {
  const t = useMessages("loadingStates", loadingStatesMessages, labels);
  return (
    <TextShimmer
      as="span"
      duration={duration}
      className={cn("font-medium", className)}
    >
      {children ?? t("thinking")}
    </TextShimmer>
  );
}
