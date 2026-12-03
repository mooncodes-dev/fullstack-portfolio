import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "지하철 출근길 독서 블로그",
  description: "지하철 출근길에 읽은 책과 감상을 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 책 제목으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
