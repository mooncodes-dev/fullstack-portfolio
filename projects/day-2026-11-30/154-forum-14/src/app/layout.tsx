import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "향수 취향 포럼",
  description: "향수 취향과 추천 질문을 나누고, 향수 이름으로 게시글을 검색할 수 있다. 방문자가 게시글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
