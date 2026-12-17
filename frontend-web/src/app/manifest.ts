import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Smart Home and Farm",
    short_name: "SHF",
    id: "/",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#f6faf8",
    theme_color: "#00694d",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
