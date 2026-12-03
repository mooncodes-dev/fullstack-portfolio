import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 양봉 입문 블로그",
  description: "양봉 입문 과정과 벌통 관리 기록을 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 벌통 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
