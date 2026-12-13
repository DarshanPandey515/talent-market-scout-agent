import type { SVGProps } from "react";
const DRAWING =
  '<g><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.75 10.5 a5.25 5.25 0 0 1 10.5 0 v2.6 c0 1.4 .6 2.7 1.6 3.6 l.15 .15 c.7 .65 .25 1.85 -.7 1.85 H5.7 c-.95 0 -1.4 -1.2 -.7 -1.85 l.15 -.15 c1 -.9 1.6 -2.2 1.6 -3.6 Z"></path><path d="M10 21 c.55 .45 1.25 .7 2 .7 s1.45 -.25 2 -.7"></path><path d="M12 2.5 V5.25"></path></g></g>';
export type OutlineAlertsIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function OutlineAlertsIcon({
  size = 24,
  title,
  ...props
}: OutlineAlertsIconProps) {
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
