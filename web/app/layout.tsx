import type { Metadata } from "next";
import { IBM_Plex_Sans, IBM_Plex_Mono, VT323 } from "next/font/google";
import "./tokens.css";

const sans = IBM_Plex_Sans({
  weight: ["400", "600"],
  subsets: ["latin"],
  display: "swap",
  variable: "--font-sans",
});

const mono = IBM_Plex_Mono({
  weight: ["500"],
  subsets: ["latin"],
  display: "swap",
  variable: "--font-mono",
});

const pixel = VT323({
  weight: ["400"],
  subsets: ["latin"],
  display: "swap",
  variable: "--font-pixel",
});

const DESCRIPTION = "Ask a health question. Hear a patient who answered it at an FDA meeting.";

export const metadata: Metadata = {
  title: "Heard",
  description: DESCRIPTION,
  metadataBase: new URL("https://heard-voices.vercel.app"),
  openGraph: {
    title: "Heard",
    description: DESCRIPTION,
    url: "/",
    siteName: "Heard",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "Heard",
    description: DESCRIPTION,
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} ${pixel.variable}`}>
      <body>{children}</body>
    </html>
  );
}
