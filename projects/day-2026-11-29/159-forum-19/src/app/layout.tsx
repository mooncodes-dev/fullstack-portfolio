import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "연극 포럼",
  description: "연극의 대본과 공연을 토론하고, 공연 제목으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
