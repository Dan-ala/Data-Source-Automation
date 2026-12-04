import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans } from "next/font/google";
import "./globals.css";

const ibmPlexSans = IBM_Plex_Sans({
  weight: ["400", "500", "600", "700"],
  subsets: ["latin"],
  variable: "--font-ibm-plex-sans",
  display: "swap",
});

export const viewport: Viewport = {
  themeColor: "#004A93",
};

export const metadata: Metadata = {
  title: "CADIT | Sistema de Fuentes de Datos UNIMINUTO",
  description: "Sistema de automatización, monitoreo y orquestación de fuentes de datos para la unidad CADIT de UNIMINUTO.",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "DSA CADIT",
  },
  icons: {
    icon: [
      { url: "/brand/CADIT-icono-cabeza.svg", type: "image/svg+xml" },
      { url: "/brand/icon-192.png", sizes: "192x192", type: "image/png" },
    ],
    apple: [
      { url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" },
    ],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es" className={ibmPlexSans.variable}>
      <body className="bg-cadit-fog text-cadit-navy font-sans min-h-screen flex flex-col antialiased">
        {children}
      </body>
    </html>
  );
}
