import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "작곡 포트폴리오",
  description: "작곡한 곡과 악보를 정리하고, 곡 이름으로 작품을 검색할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
