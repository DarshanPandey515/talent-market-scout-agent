import { type SVGProps, useId } from "react";
const DRAWING =
  '<defs><g id="__ID__-pane"><path d="M12 3 V14.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"></path><path d="M7.5 10.5 L11 14 c.55 .55 1.45 .55 2 0 L16.5 10.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"></path><path d="M3.25 15.5 v1.25 c0 2.35 1.9 4.25 4.25 4.25 h9 c2.35 0 4.25 -1.9 4.25 -4.25 V15.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"></path></g><g id="__ID__-ink" fill="currentColor"></g><linearGradient id="__ID__-gloss" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.32"></stop><stop offset="1" stop-color="#fff" stop-opacity="0"></stop></linearGradient><linearGradient id="__ID__-milk" gradientUnits="userSpaceOnUse" x1="0" y1="2" x2="0" y2="22"><stop offset="0" stop-color="#fff" stop-opacity="0.4"></stop><stop offset="1" stop-color="#fff" stop-opacity="0.05"></stop></linearGradient><filter id="__ID__-frost" x="-3" y="-3" width="30" height="30" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="1.4"></feGaussianBlur></filter><mask id="__ID__-ink-mask" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><use href="#__ID__-ink" style="color:#fff"></use></mask><mask id="__ID__-clear" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><rect x="-3" y="-3" width="30" height="30" fill="#fff"></rect><use href="#__ID__-pane" style="color:#000"></use></mask><mask id="__ID__-glass" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><use href="#__ID__-pane" style="color:#fff"></use></mask><filter id="__ID__-inset" x="-3" y="-3" width="30" height="30" filterUnits="userSpaceOnUse"><feMorphology operator="erode" radius="0.45"></feMorphology></filter><mask id="__ID__-inner" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><g filter="url(#__ID__-inset)"><use href="#__ID__-pane" style="color:#fff"></use></g></mask><mask id="__ID__-rim" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><use href="#__ID__-pane" style="color:#fff"></use><g filter="url(#__ID__-inset)"><use href="#__ID__-pane" style="color:#000"></use></g></mask><filter id="__ID__-core" x="-3" y="-3" width="30" height="30" filterUnits="userSpaceOnUse"><feMorphology operator="erode" radius="0.55"></feMorphology><feGaussianBlur stdDeviation="0.44000000000000006"></feGaussianBlur></filter><mask id="__ID__-fresnel" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><use href="#__ID__-pane" style="color:#fff"></use><g filter="url(#__ID__-core)"><use href="#__ID__-pane" style="color:#000"></use></g></mask><linearGradient id="__ID__-through" gradientUnits="userSpaceOnUse" x1="0" y1="2" x2="0" y2="22"><stop offset="0" stop-color="#fff" stop-opacity="0.7"></stop><stop offset="0.5" stop-color="#fff" stop-opacity="0.2"></stop><stop offset="1" stop-color="#fff" stop-opacity="0.85"></stop></linearGradient><mask id="__ID__-glint" maskUnits="userSpaceOnUse" x="-3" y="-3" width="30" height="30"><g filter="url(#__ID__-inset)"><use href="#__ID__-pane" style="color:#fff"></use></g><g filter="url(#__ID__-inset)"><use href="#__ID__-pane" style="color:#000" transform="translate(0.35 0.55)"></use></g></mask><linearGradient id="__ID__-cut" gradientUnits="userSpaceOnUse" x1="3" y1="3" x2="21" y2="21"><stop offset="0" stop-color="#fff"></stop><stop offset="0.45" stop-color="#fff" stop-opacity="0.55"></stop><stop offset="1" stop-color="#fff" stop-opacity="0"></stop></linearGradient><linearGradient id="__ID__-shade" gradientUnits="userSpaceOnUse" x1="3" y1="3" x2="21" y2="21"><stop offset="0.4" stop-color="currentColor" stop-opacity="0"></stop><stop offset="1" stop-color="currentColor" stop-opacity="0.75"></stop></linearGradient></defs><g mask="url(#__ID__-clear)"><use href="#__ID__-ink"></use><rect x="-3" y="-3" width="30" height="30" fill="url(#__ID__-gloss)" mask="url(#__ID__-ink-mask)"></rect></g><g mask="url(#__ID__-glass)"><rect x="-3" y="-3" width="30" height="30" fill="currentColor" opacity="0.78"></rect><g filter="url(#__ID__-frost)" opacity="0.75"><use href="#__ID__-ink"></use></g><rect x="-3" y="-3" width="30" height="30" fill="url(#__ID__-milk)" opacity="0.45"></rect><rect x="-3" y="-3" width="30" height="30" fill="url(#__ID__-through)" mask="url(#__ID__-fresnel)" opacity="0.45"></rect><rect x="-3" y="-3" width="30" height="30" fill="#fff" mask="url(#__ID__-glint)"></rect><g mask="url(#__ID__-inner)" fill="#fff"><path d="M-2 14 L14 -2 L16.5 -2 L-2 16.5 Z" opacity="0.22"></path></g><g mask="url(#__ID__-rim)"><rect x="-3" y="-3" width="30" height="30" fill="url(#__ID__-shade)"></rect><rect x="-3" y="-3" width="30" height="30" fill="url(#__ID__-cut)"></rect></g></g><g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><g></g></g>';
const drawing = (id: string) => DRAWING.split("__ID__").join(id);
export type GlassDownloadIconProps = Omit<
  SVGProps<SVGSVGElement>,
  "children"
> & {
  size?: number | string;
  title?: string;
};
export function GlassDownloadIcon({
  size = 24,
  title,
  ...props
}: GlassDownloadIconProps) {
  const id = `bi${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="-1 -1 26 26"
      width={size}
      height={size}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      {...props}
    >
      {title ? <title>{title}</title> : null}
      <g dangerouslySetInnerHTML={{ __html: drawing(id) }} />
    </svg>
  );
}
