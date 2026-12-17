import "@fontsource/cormorant-garamond/400.css";
import "@fontsource/cormorant-garamond/400-italic.css";
import "@fontsource/cormorant-garamond/500.css";
import "@fontsource/cormorant-garamond/600.css";
import "@fontsource/manrope/300.css";
import "@fontsource/manrope/400.css";
import "@fontsource/manrope/500.css";
import "@fontsource/manrope/600.css";

import { AuthProvider } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import "./globals.css";

export const metadata = {
  title: "UNSAID — Quiet Sanctuary Companion",
  description:
    "A privacy-first, emotionally adaptive digital sanctuary with client-side encrypted Vault, Blank Mode, and Conversation Gym.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="dark" data-theme="pastel" data-reduce-motion="false">
      <head>
        <meta name="color-scheme" content="dark" />
      </head>
      <body className="antialiased">
        <AuthProvider>
          <AppShell>{children}</AppShell>
        </AuthProvider>
      </body>
    </html>
  );
}
