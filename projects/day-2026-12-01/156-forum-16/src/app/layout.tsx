import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "등산 입문 포럼",
  description: "등산 입문 질문과 코스 추천을 나누고, 산 이름으로 게시글을 검색할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
