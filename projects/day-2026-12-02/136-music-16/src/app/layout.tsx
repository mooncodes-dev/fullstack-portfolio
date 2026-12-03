import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "바이올린 연주 공유",
  description: "바이올린 연주곡과 연습 기록을 공유하고, 곡 이름으로 검색할 수 있다. 방문자가 연주에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
