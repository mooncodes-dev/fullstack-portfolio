import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "ReserveFlow AI — 예약·상담·CRM 올인원",
    template: "%s · ReserveFlow AI",
  },
  description:
    "예약 접수부터 24시간 AI 상담, 예약금 결제, 칸반 CRM, 노쇼 방지 알림까지. 예약 기반 매장을 위한 올인원 B2B SaaS.",
  keywords: ["예약 관리", "B2B SaaS", "AI 상담", "CRM", "노쇼 방지", "미용실 예약", "병원 예약"],
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000"),
  openGraph: {
    title: "ReserveFlow AI — 예약·상담·CRM 올인원",
    description: "예약 접수부터 재방문 케어까지 한 화면에서 끝내는 매장 운영 OS.",
    type: "website",
    locale: "ko_KR",
  },
  robots: { index: true, follow: true },
};

const themeScript = `
(function() {
  try {
    var mode = localStorage.getItem('rf-theme') || 'light';
    var dark = mode === 'dark' || (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (dark) document.documentElement.classList.add('dark');
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://cdn.jsdelivr.net" />
        <link
          rel="stylesheet"
          href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
        />
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-dvh antialiased">{children}</body>
    </html>
  );
}
