import type { SVGProps } from "react";
const DRAWING =
  '<g><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21.5 c-.5 0 -1 -.2 -1.4 -.6 C7.4 17.9 4.25 14.4 4.25 10.25 4.25 5.9 7.7 2.5 12 2.5 s7.75 3.4 7.75 7.75 c0 4.15 -3.15 7.65 -6.35 10.65 -.4 .4 -.9 .6 -1.4 .6 Z"></path><path d="M9 10.25 a3 3 0 1 0 6 0 a3 3 0 1 0 -6 0 Z"></path></g></g>';
export type OutlineLocationIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function OutlineLocationIcon({
  size = 24,
  title,
  ...props
}: OutlineLocationIconProps) {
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
