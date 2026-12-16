import { useEffect, useState } from "react";
import { api } from "../../lib/api";

/**
 * Resolve a post's image_url to an <img src>. Real API image URLs require the Bearer token, so fetch them
 * through Axios as a Blob and manage the object URL lifecycle; data/blob URLs pass through unchanged.
 */
export function useImageSrc(imageUrl?: string | null): string | null {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    if (!imageUrl) {
      setSrc(null);
      return;
    }
    if (imageUrl.startsWith("data:") || imageUrl.startsWith("blob:") || imageUrl.startsWith("http")) {
      setSrc(imageUrl);
      return;
    }
    let cancelled = false;
    let objectUrl: string | null = null;
    const path = imageUrl.startsWith("/api/v1") ? imageUrl.slice("/api/v1".length) : imageUrl;
    api
      .get<Blob>(path, { responseType: "blob" })
      .then(({ data }) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(data);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (!cancelled) setSrc(null);
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [imageUrl]);

  return src;
}
