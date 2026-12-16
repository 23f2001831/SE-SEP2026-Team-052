import { useInfiniteQuery } from "@tanstack/react-query";
import { api } from "./api";

/** One page of a list the API sends a page at a time; `next` is the X-Next-Cursor header, when there is more. */
export interface Page<T> {
  items: T[];
  next: string | null;
}

export async function getPage<T>(url: string, params: Record<string, unknown>): Promise<Page<T>> {
  const res = await api.get<T[]>(url, { params });
  return { items: res.data, next: (res.headers["x-next-cursor"] as string | undefined) || null };
}

interface Options {
  params?: Record<string, unknown>;
  retry?: boolean | number;
  refetchInterval?: number;
}

/** A growing list, `limit` rows at a time, newest first: `items` holds every page loaded so far. */
export function usePaged<T>(queryKey: unknown[], url: string, limit: number, { params, ...options }: Options = {}) {
  const query = useInfiniteQuery({
    queryKey,
    queryFn: ({ pageParam }) => getPage<T>(url, { ...params, limit, before: pageParam ?? undefined }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next,
    ...options,
  });
  return { ...query, items: query.data?.pages.flatMap((p) => p.items) ?? [] };
}
