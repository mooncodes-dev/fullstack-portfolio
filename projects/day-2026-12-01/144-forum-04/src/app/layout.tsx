import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려묘 행동 포럼",
  description: "반려묘 행동 질문과 해결법을 나누고, 고양이 이름으로 게시글을 검색할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
