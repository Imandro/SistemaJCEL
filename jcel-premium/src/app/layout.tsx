import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { AppProviders } from "@/components/providers/app-providers";

const inter = Inter({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const jetBrainsMono = JetBrains_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "JCEL | Tienda tecnológica premium",
  description:
    "Teléfonos, accesorios y servicios técnicos premium con atención rápida por WhatsApp.",
  metadataBase: new URL(
    process.env.NEXT_PUBLIC_SITE_URL || "https://jcel-premium.netlify.app"
  ),
  keywords: [
    "JCEL",
    "tienda tecnológica",
    "smartphones",
    "accesorios",
    "reparación de celulares",
    "WhatsApp",
  ],
  openGraph: {
    title: "JCEL | Tecnología Premium en Tus Manos",
    description:
      "Catálogo premium de smartphones, accesorios y reparaciones profesionales.",
    type: "website",
    locale: "es_MX",
    url: process.env.NEXT_PUBLIC_SITE_URL || "https://jcel-premium.netlify.app",
    images: [
      {
        url: "/logo-jcel.png",
        width: 1200,
        height: 630,
        alt: "JCEL tienda tecnológica premium",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "JCEL | Tecnología Premium en Tus Manos",
    description:
      "Teléfonos, accesorios y servicios técnicos premium con atención rápida por WhatsApp.",
    images: ["/logo-jcel.png"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="es"
      className={`${inter.variable} ${jetBrainsMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-[#030712]">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
