import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "SHF Viewer — Smart Home and Farm",
    short_name: "SHF Viewer",
    description: "Read-only monitoring for Smart Home, Poultry Farm, Hydroponics and Soil Irrigation.",
    start_url: "/en",
    display: "standalone",
    background_color: "#f6faf8",
    theme_color: "#1c7c68",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
    ],
  };
}
