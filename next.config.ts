import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  images: {
    unoptimized: true,
  },
  async rewrites() {
    // On Vercel, /api/* is routed to api/index.py via vercel.json.
    // Locally or in unified Docker/Cloud Run (INTERNAL_BACKEND_URL or development),
    // proxy /api/*, /uploads/*, and /health to the FastAPI process on port 8000.
    if (process.env.NODE_ENV === "development" || !process.env.VERCEL) {
      const backendUrl = process.env.INTERNAL_BACKEND_URL || "http://127.0.0.1:8000";
      return [
        { source: "/api/:path*", destination: `${backendUrl}/api/:path*` },
        { source: "/uploads/:path*", destination: `${backendUrl}/uploads/:path*` },
        { source: "/health", destination: `${backendUrl}/health` },
      ];
    }
    return [];
  },
};

export default nextConfig;
