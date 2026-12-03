import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 출근길 기록 블로그",
  description: "출근길 풍경과 아침 루틴을 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 날짜별로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
