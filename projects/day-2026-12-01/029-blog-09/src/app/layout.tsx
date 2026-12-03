import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 퀼트 만들기 블로그",
  description: "퀼트 만들기 과정과 완성품을 기록하고, 퀼트 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
