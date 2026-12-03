import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "만화 작가 포트폴리오",
  description: "그린 만화와 에피소드를 정리하고, 만화 제목으로 검색할 수 있다. 방문자가 만화에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
