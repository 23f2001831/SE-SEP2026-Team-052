import { useEffect, useRef } from "react";
import { animate, useInView, useReducedMotion } from "motion/react";

/** Counts from 0 to `value` once the number scrolls into view. */
export function CountUp({ value, format }: { value: number; format: (n: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  const reduce = useReducedMotion();

  useEffect(() => {
    const el = ref.current;
    if (!el || !inView) return;
    if (reduce) {
      el.textContent = format(value);
      return;
    }
    const ctl = animate(0, value, {
      duration: 1.1,
      ease: "easeOut",
      onUpdate: (v) => (el.textContent = format(v)),
    });
    return () => ctl.stop();
  }, [inView, value, format, reduce]);

  return <span ref={ref}>{format(0)}</span>;
}
