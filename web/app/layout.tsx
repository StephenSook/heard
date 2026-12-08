import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Heard",
  description: "Ask a health question. Hear a patient who answered it at an FDA meeting.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
