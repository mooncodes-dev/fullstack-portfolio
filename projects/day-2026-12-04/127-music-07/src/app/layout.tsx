import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "하모니카 연주 공유 플랫폼",
  description: "하모니카 연주 영상과 악보를 공유하고, 방문자가 연주에 좋아요를 누를 수 있다. 곡 이름으로 연주를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
