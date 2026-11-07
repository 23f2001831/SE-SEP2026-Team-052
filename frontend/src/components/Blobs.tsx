/** Soft animated gradient blobs used as page ambience. Pure CSS, no WebGL. */
export function Blobs({ className = "" }: { className?: string }) {
  return (
    <div className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`} aria-hidden="true">
      <div className="absolute -left-24 -top-24 h-80 w-80 animate-blob rounded-full bg-grape/40 blur-3xl dark:bg-sky/10" />
      <div className="absolute -right-16 top-10 h-72 w-72 animate-blob rounded-full bg-bubble/35 blur-3xl [animation-delay:-4s] dark:bg-bubble/10" />
      <div className="absolute bottom-[-6rem] left-1/3 h-80 w-80 animate-blob rounded-full bg-lime/40 blur-3xl [animation-delay:-8s] dark:bg-lime/10" />
    </div>
  );
}
