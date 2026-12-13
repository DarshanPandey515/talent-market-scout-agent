import type { SVGProps } from "react";
const DRAWING =
  '<g><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10.53 3.64 Q12 2.4 13.47 3.64 L13.47 3.64 Q14.95 4.89 16.87 5.05 L16.87 5.05 Q18.79 5.21 18.95 7.13 L18.95 7.13 Q19.11 9.05 20.36 10.53 L20.36 10.53 Q21.6 12 20.36 13.47 L20.36 13.47 Q19.11 14.95 18.95 16.87 L18.95 16.87 Q18.79 18.79 16.87 18.95 L16.87 18.95 Q14.95 19.11 13.47 20.36 L13.47 20.36 Q12 21.6 10.53 20.36 L10.53 20.36 Q9.05 19.11 7.13 18.95 L7.13 18.95 Q5.21 18.79 5.05 16.87 L5.05 16.87 Q4.89 14.95 3.64 13.47 L3.64 13.47 Q2.4 12 3.64 10.53 L3.64 10.53 Q4.89 9.05 5.05 7.13 L5.05 7.13 Q5.21 5.21 7.13 5.05 L7.13 5.05 Q9.05 4.89 10.53 3.64 Z"></path><path d="M8.25 12.25 L9.87 13.87 Q10.75 14.75 11.61 13.84 L15.75 9.5"></path></g></g>';
export type OutlineVerifiedIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function OutlineVerifiedIcon({
  size = 24,
  title,
  ...props
}: OutlineVerifiedIconProps) {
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
