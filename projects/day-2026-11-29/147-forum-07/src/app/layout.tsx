import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스노보드 포럼",
  description: "스노보드 슬로프와 장비 정보를 토론하고, 슬로프 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
