import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 역사 탐방 블로그",
  description: "역사 유적지 탐방 기록을 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 유적지 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
