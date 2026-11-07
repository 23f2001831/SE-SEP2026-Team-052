import { forwardRef } from "react";
import { motion, type HTMLMotionProps } from "motion/react";
import { Loader2 } from "lucide-react";

interface Props extends HTMLMotionProps<"button"> {
  variant?: "primary" | "lime" | "ink" | "ghost" | "outline" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}

const sizes = {
  sm: "text-xs px-3 py-1.5 gap-1.5",
  md: "text-sm px-4 py-2.5 gap-2",
  lg: "text-base px-6 py-3 gap-2",
};

const variants: Record<string, string> = {
  primary: "bg-grape text-white shadow-soft hover:bg-grape-600 dark:bg-fg dark:text-ink dark:shadow-none dark:hover:bg-white",
  lime: "bg-lime text-ink border-2 border-fg shadow-pop-sm hover:shadow-pop",
  ink: "bg-ink text-white hover:bg-black",
  ghost: "text-fg hover:bg-grape/10",
  outline: "border-2 border-line bg-card text-fg hover:border-grape hover:text-grape dark:hover:border-fg dark:hover:text-fg",
  danger: "bg-bubble text-white hover:brightness-95",
};

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", size = "md", loading, className = "", children, disabled, ...rest },
  ref
) {
  return (
    <motion.button
      ref={ref}
      whileHover={disabled || loading ? undefined : { y: -2 }}
      whileTap={disabled || loading ? undefined : { scale: 0.96 }}
      transition={{ type: "spring", stiffness: 500, damping: 25 }}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center rounded-full font-semibold transition-[background,box-shadow,color,border-color] disabled:cursor-not-allowed disabled:opacity-45 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-grape/30 ${sizes[size]} ${variants[variant]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children as React.ReactNode}
    </motion.button>
  );
});
