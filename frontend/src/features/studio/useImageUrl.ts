import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { imageBlob, type PostImage } from "./api";

/**
 * A post image as a local object URL an <img> can show. Image files need the sign-in header, so they are
 * fetched once as blobs and cached; an image never changes (a change is a new image), so they never go stale.
 */
export function useImageUrl(image: PostImage | null | undefined): string | undefined {
  const { data } = useQuery({
    queryKey: ["post-image", image?.url],
    queryFn: async () => URL.createObjectURL(await imageBlob(image!.url)),
    enabled: !!image,
    staleTime: Infinity,
    gcTime: Infinity,
  });
  return image ? data : undefined;
}

/** The brand kit's logo as a local URL (logo files need the sign-in header too). Shares the image box's cache. */
export function useLogoUrl(url: string | null | undefined): string | undefined {
  const { data } = useQuery({
    queryKey: ["logo", url],
    queryFn: async () => URL.createObjectURL((await api.get<Blob>(url!, { responseType: "blob" })).data),
    enabled: !!url,
    staleTime: Infinity,
    gcTime: Infinity,
  });
  return url ? data : undefined;
}
