import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { Providers } from "@/components/layout/providers";
import "./globals.css";

// Type (docs/ui-ux.md 2): Bricolage Grotesque for headings, Geist for body, Geist Mono for numbers.
// All three are bundled from npm packages (SIL OFL 1.1), so a build never depends on a font CDN.
const bricolage = localFont({
  src: "../../node_modules/@fontsource-variable/bricolage-grotesque/files/bricolage-grotesque-latin-opsz-normal.woff2",
  variable: "--font-bricolage",
  weight: "200 800",
  display: "swap",
});

const title = "LabLint · Every number in your lab report, recomputed";
const description =
  "LabLint recomputes every number in a student lab report from the report's own raw data, and shows the calculation behind every flag.";

export const metadata: Metadata = {
  metadataBase: new URL("https://lablint.vercel.app"),
  title,
  description,
  // The preview image is the opengraph-image file next to this layout.
  openGraph: { type: "website", siteName: "LabLint", title, description },
  twitter: { card: "summary_large_image" },
};

// Matches --background, so the browser chrome blends with the page.
export const viewport: Viewport = { themeColor: "#0c0b0a", colorScheme: "dark" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`dark ${GeistSans.variable} ${bricolage.variable} ${GeistMono.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">
        {/* First tab stop on every page (WCAG 2.4.1). It slides in with a transform when focused. */}
        <a
          href="#main"
          className="fixed top-3 left-3 z-[100] -translate-y-24 rounded-full bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-transform duration-(--dur-fast) focus-visible:translate-y-0"
        >
          Skip to content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
