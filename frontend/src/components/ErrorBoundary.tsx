import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

/** Catches an error inside a page and shows a message with a retry, so a page is never left blank. */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Page error:", error, info.componentStack);
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    // Moving to another page clears the error.
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="mx-auto mt-24 max-w-md rounded-3xl border-2 border-fg bg-card p-6 text-center shadow-pop" role="alert">
        <AlertTriangle className="mx-auto h-8 w-8 text-tang-700" />
        <h1 className="mt-3 font-display text-xl font-bold">Something went wrong on this page</h1>
        <p className="mt-1 text-sm text-muted">{this.state.error.message}</p>
        <button
          type="button"
          onClick={() => this.setState({ error: null })}
          className="mt-4 inline-flex items-center gap-1.5 rounded-full border-2 border-fg bg-lime px-4 py-2 text-sm font-semibold text-ink"
        >
          <RotateCcw className="h-4 w-4" /> try again
        </button>
      </div>
    );
  }
}
