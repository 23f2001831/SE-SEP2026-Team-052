import { useEffect, useState } from "react";
import { fetchImage } from "./api";

/**
 * A src for an <img>: data: URLs as they are, API paths fetched with the sign-in token into an object URL
 * (freed again when the url changes or the component goes away). The url changes with every new image.
 */
export function useImageSrc(url: string | null | undefined) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    if (!url) return setSrc(null);
    if (url.startsWith("data:") || url.startsWith("blob:")) return setSrc(url);
    let objectUrl: string | null = null;
    let live = true;
    fetchImage(url)
      .then((blob) => {
        if (!live) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => live && setSrc(null));
    return () => {
      live = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);
  return src;
}
