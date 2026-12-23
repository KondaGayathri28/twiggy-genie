import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Twiggy Genie – Order Food from Any AI Assistant over MCP",
  description:
    "AI-powered food ordering application using the Model Context Protocol (MCP) with strict safety guardrails.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <AuthProvider>
          <Navbar />
          <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
          <footer className="mt-12 border-t border-gray-200 bg-white py-5 text-center text-xs text-gray-500">
            Twiggy Genie &middot; Order Food from Any AI Assistant over MCP &middot; Real competition dataset integrated
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
