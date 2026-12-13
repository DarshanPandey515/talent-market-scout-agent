import type { SVGProps } from "react";
const DRAWING =
  '<g><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 12 a9.25 9.25 0 1 0 18.5 0 a9.25 9.25 0 1 0 -18.5 0 Z"></path><path d="M15.23 8.17 Q16.25 7.75 15.83 8.77 L14.17 12.73 Q13.75 13.75 12.73 14.17 L8.77 15.83 Q7.75 16.25 8.17 15.23 L9.83 11.27 Q10.25 10.25 11.27 9.83 Z"></path></g></g>';
export type OutlineCompassIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function OutlineCompassIcon({
  size = 24,
  title,
  ...props
}: OutlineCompassIconProps) {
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
