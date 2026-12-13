import type { SVGProps } from "react";
const DRAWING =
  '<g><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 V14.5"></path><path d="M7.5 10.5 L11 14 c.55 .55 1.45 .55 2 0 L16.5 10.5"></path><path d="M3.25 15.5 v1.25 c0 2.35 1.9 4.25 4.25 4.25 h9 c2.35 0 4.25 -1.9 4.25 -4.25 V15.5"></path></g></g>';
export type OutlineDownloadIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function OutlineDownloadIcon({
  size = 24,
  title,
  ...props
}: OutlineDownloadIconProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      width={size}
      height={size}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      {...props}
    >
      {title ? <title>{title}</title> : null}
      <g dangerouslySetInnerHTML={{ __html: DRAWING }} />
    </svg>
  );
}
