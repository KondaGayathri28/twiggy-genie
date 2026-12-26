/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  env: {
    // Priority:
    // 1. Explicit NEXT_PUBLIC_API_BASE_URL from environment
    // 2. Same-origin ("") on Vercel Services
    // 3. Deployed Render backend when building on Render
    // 4. Local FastAPI backend during local dev / RUN.bat
    NEXT_PUBLIC_API_BASE_URL:
      process.env.NEXT_PUBLIC_API_BASE_URL !== undefined
        ? process.env.NEXT_PUBLIC_API_BASE_URL
        : process.env.VERCEL
        ? ""
        : process.env.RENDER
        ? "https://twiggy-genie-jy7g.onrender.com"
        : "http://localhost:8000",
  },
};

module.exports = nextConfig;
