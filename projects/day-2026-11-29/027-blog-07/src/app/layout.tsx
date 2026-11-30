import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 전통 시장 먹거리 블로그",
  description: "전통 시장의 먹거리와 가게를 기록하고, 음식 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
