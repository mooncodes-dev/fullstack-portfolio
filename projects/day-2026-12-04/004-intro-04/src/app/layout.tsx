import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "워킹맘의 자기소개 페이지",
  description: "일과 육아를 병행하는 워킹맘의 하루와 노하우를 소개하고, 주제별로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
