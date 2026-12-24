import React, { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

// How far the bubble must stay from the screen edge, in px.
const VIEWPORT_MARGIN = 12;

// Anything the keyboard can already reach on its own.
const FOCUSABLE = "a[href], button, input, select, textarea, [tabindex]";

// Rendered into <body> (not next to the trigger) for the same reason
// CategorySelect's menu is: panels clip overflow for their rounded corners,
// so a tooltip positioned normally would get cut off near a panel's edge.
export default function Tooltip({ text, children, block = false }) {
  const [style, setStyle] = useState(null);
  const triggerRef = useRef(null);
  const bubbleRef = useRef(null);
  const bubbleId = useId();
  // Plain words (a glossary term, a label) get their own Tab stop so the
  // explanation is reachable without a mouse; a wrapped button or link
  // already has one, and a second stop around it would only be noise.
  const [ownTabStop, setOwnTabStop] = useState(false);
  useLayoutEffect(() => {
    if (triggerRef.current) setOwnTabStop(!triggerRef.current.querySelector(FOCUSABLE));
  }, [text]);

  // The bubble is centered on the trigger via a CSS transform
  // (translateX(-50%)). That's fine almost everywhere, but a trigger near
  // the left or right edge of the screen (e.g. a tag in the leftmost
  // column of a card) centers the bubble straight off the edge, clipping
  // its text. Once the bubble's real rendered width is known, nudge its
  // anchor point back on-screen before the browser paints, so it never
  // visibly overflows.
  useLayoutEffect(() => {
    if (!style || !bubbleRef.current) {
      return;
    }

    const halfWidth = bubbleRef.current.getBoundingClientRect().width / 2;
    const minLeft = halfWidth + VIEWPORT_MARGIN;
    const maxLeft = window.innerWidth - halfWidth - VIEWPORT_MARGIN;
    const clampedLeft = Math.min(Math.max(style.left, minLeft), maxLeft);

    if (clampedLeft !== style.left) {
      setStyle((current) => (current ? { ...current, left: clampedLeft } : current));
    }
    // Only the position needs to re-run this check, not every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [style && style.left, style && style.top]);

  // Phones have no hover: a tap opens the explanation, and a tap anywhere
  // else or scrolling closes it (a fixed bubble would otherwise float away
  // from its word while the page scrolls).
  const isOpen = style !== null;
  useEffect(() => {
    if (!isOpen) return undefined;
    const closeOnOutside = (event) => {
      if (triggerRef.current && !triggerRef.current.contains(event.target)) setStyle(null);
    };
    const close = () => setStyle(null);
    // Escape closes it without moving focus (WCAG 1.4.13).
    const closeOnEscape = (event) => event.key === "Escape" && setStyle(null);
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    window.addEventListener("scroll", close, { passive: true });
    return () => {
      document.removeEventListener("pointerdown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("scroll", close);
    };
  }, [isOpen]);

  if (!text) {
    return children;
  }

  const show = () => {
    const rect = triggerRef.current.getBoundingClientRect();
    setStyle({
      position: "fixed",
      left: rect.left + rect.width / 2,
      top: rect.top - 10
    });
  };

  const hide = () => setStyle(null);

  // Mouse: hover. Touch and pen: tap to toggle. Pointer events (not mouse
  // events) so the fake mouse events phones send after a tap are ignored.
  const onPointerEnter = (event) => event.pointerType === "mouse" && show();
  const onPointerLeave = (event) => event.pointerType === "mouse" && hide();
  const onPointerUp = (event) => {
    if (event.pointerType !== "mouse") (isOpen ? hide : show)();
  };

  return (
    <span
      ref={triggerRef}
      className={`tooltip-trigger${block ? " tooltip-trigger--block" : ""}`}
      onPointerEnter={onPointerEnter}
      onPointerLeave={onPointerLeave}
      onPointerUp={onPointerUp}
      onFocus={show}
      onBlur={hide}
      tabIndex={ownTabStop ? 0 : undefined}
      aria-describedby={isOpen ? bubbleId : undefined}
    >
      {children}
      {style
        ? createPortal(
            <span ref={bubbleRef} id={bubbleId} className="tooltip-bubble" role="tooltip" style={style}>
              {text}
            </span>,
            document.body
          )
        : null}
    </span>
  );
}
