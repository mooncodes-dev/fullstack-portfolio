import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "영화 포럼 사이트",
  description: "영화 감상과 평론을 나누는 포럼으로, 방문자가 게시글에 좋아요를 누를 수 있다. 영화 제목으로 게시글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
