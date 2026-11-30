import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "베이킹 초보 포럼",
  description: "베이킹 초보의 질문과 답변을 나누고, 질문 제목으로 게시글을 검색할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
