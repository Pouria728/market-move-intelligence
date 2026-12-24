import { useEffect, useRef, useState } from "react";

/**
 * True once the element has scrolled into view (and stays true after -
 * this is an entrance effect, not a toggle). Lets a card fade/slide in the
 * moment it's actually worth looking at, instead of all at once on mount.
 */
export default function useRevealOnScroll() {
  const ref = useRef(null);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) {
      return undefined;
    }

    if (typeof IntersectionObserver === "undefined") {
      setIsVisible(true);
      return undefined;
    }

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsVisible(true);
          observer.disconnect();
        }
      },
      // Any part on screen (not a share of the element): on a phone a card
      // is thousands of pixels tall, so even 8% of it may never fit in the
      // visible strip - and the visitor would stare at an empty space.
      { threshold: 0, rootMargin: "0px 0px -60px 0px" }
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return [ref, isVisible];
}
