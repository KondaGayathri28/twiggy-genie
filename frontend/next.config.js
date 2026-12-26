/** @type {import('next').NextConfig} */
const isRender = Boolean(
  process.env.RENDER ||
    process.env.RENDER_EXTERNAL_URL ||
    process.env.RENDER_SERVICE_ID ||
    process.env.RENDER_SERVICE_NAME
);

const nextConfig = {
  reactStrictMode: true,
  env: {
    // Priority:
    // 1. Explicit NEXT_PUBLIC_API_BASE_URL from environment
    // 2. Same-origin ("") on Vercel Services
    // 3. Deployed Render backend when building on Render
    // 4. Local FastAPI backend during local dev / RUN.bat
    NEXT_PUBLIC_API_BASE_URL:
      process.env.NEXT_PUBLIC_API_BASE_URL &&
      process.env.NEXT_PUBLIC_API_BASE_URL.trim() !== ""
        ? process.env.NEXT_PUBLIC_API_BASE_URL.trim().replace(/\/+$/, "")
        : process.env.VERCEL
        ? ""
        : isRender
        ? "https://twiggy-genie-jy7g.onrender.com"
        : "http://localhost:8000",
  },
};

module.exports = nextConfig;
