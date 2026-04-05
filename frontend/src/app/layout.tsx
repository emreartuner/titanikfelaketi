import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DecisionHub AI",
  description: "AI-powered decision orchestration platform",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-gray-50 text-gray-900 antialiased">
        <div className="min-h-screen flex flex-col">
          <header className="bg-white border-b px-6 py-4">
            <div className="max-w-7xl mx-auto flex justify-between items-center">
              <h1 className="text-xl font-bold">DecisionHub AI</h1>
              <nav className="flex gap-4 text-sm text-gray-600">
                <span>Dashboard</span>
                <span>Sessions</span>
                <span>Approvals</span>
              </nav>
            </div>
          </header>
          <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
