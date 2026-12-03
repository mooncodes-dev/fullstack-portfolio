import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "고고학 탐험 블로그",
  description: "고고학 발굴 현장과 유물 이야기를 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 유적 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
