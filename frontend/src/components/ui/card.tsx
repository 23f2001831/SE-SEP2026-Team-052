import type { ReactNode } from "react";
import { motion, type HTMLMotionProps } from "motion/react";
import { fadeUp } from "../../lib/motion";

interface Props extends HTMLMotionProps<"div"> {
  children: ReactNode;
  className?: string;
  hover?: boolean;
}

export function Card({ children, className = "", hover, ...rest }: Props) {
  return (
    <motion.div
      variants={fadeUp}
      whileHover={hover ? { y: -4, boxShadow: "0 18px 40px -18px rgba(76,52,200,0.35)" } : undefined}
      className={`rounded-3xl border-2 border-line bg-white ${className}`}
      {...rest}
    >
      {children}
    </motion.div>
  );
}
