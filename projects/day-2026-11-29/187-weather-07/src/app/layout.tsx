import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "빨래 건조 날씨 기록 페이지",
  description: "빨래 건조에 좋은 날씨와 습도를 기록하고, 지역 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
