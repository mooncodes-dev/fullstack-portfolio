import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "해수욕장 날씨 기록 페이지",
  description: "해수욕장의 날씨와 수온을 기록하고, 지역 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
