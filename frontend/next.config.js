/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
<<<<<<< HEAD
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "https://twiggy-genie-jy7g.onrender.com/:path*",
      },
    ];
=======
  env: {
    // On Vercel Services, frontend (/) and backend (/api/*) share the same origin, so default to "".
    // Locally (RUN.bat / next dev), default to http://localhost:8000 unless explicitly overridden.
    NEXT_PUBLIC_API_BASE_URL:
      process.env.NEXT_PUBLIC_API_BASE_URL !== undefined
        ? process.env.NEXT_PUBLIC_API_BASE_URL
        : process.env.VERCEL
        ? ""
        : "http://localhost:8000",
>>>>>>> 356f212 (Prepare Twiggy Genie for Vercel deployment)
  },
};

module.exports = nextConfig;