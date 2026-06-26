import type { Metadata } from "next";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";
import { ChatPanel } from "@/components/ChatPanel";

export const metadata: Metadata = {
  title: "SpendLens",
  description: "Personal finance analyzer",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ display: "flex", minHeight: "100vh", background: "#0A0A0F" }}>
        <Sidebar />
        <main style={{ flex: 1, minWidth: 0, padding: "24px 32px", overflowX: "hidden", position: "relative", zIndex: 1 }}>
          {children}
        </main>
        <ChatPanel />
      </body>
    </html>
  );
}
