import { ChevronDown } from "lucide-react";
import { Button } from "./button";
import { ErrorNote } from "./error";
import { errMsg } from "../../lib/api";

interface Paged {
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  isFetchNextPageError: boolean;
  error: unknown;
  fetchNextPage: () => unknown;
}

/** "load more" under a list that comes a page at a time; hidden once everything is loaded. */
export function LoadMore({ query, label = "load more", className = "" }: { query: Paged; label?: string; className?: string }) {
  if (!query.hasNextPage) return null;
  return (
    <div className={`flex flex-col items-center gap-2 pt-3 ${className}`}>
      {query.isFetchNextPageError && <ErrorNote message={errMsg(query.error)} />}
      <Button size="sm" variant="outline" loading={query.isFetchingNextPage} onClick={() => query.fetchNextPage()}>
        {!query.isFetchingNextPage && <ChevronDown className="h-3.5 w-3.5" />} {label}
      </Button>
    </div>
  );
}
