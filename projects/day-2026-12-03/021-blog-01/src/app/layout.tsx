import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "우주 탐사 전문 블로그",
  description: "우주 탐사 소식과 행성 이야기를 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 행성 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
