/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "https://twiggy-genie-jy7g.onrender.com/:path*",
      },
    ];
  },
};

module.exports = nextConfig;