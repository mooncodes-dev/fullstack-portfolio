import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "축제 날씨 정보",
  description: "축제별 날씨와 준비 정보를 제공하고, 축제 이름으로 날씨를 검색할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
