import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "손으로 만드는 천연 비누 블로그",
  description: "손으로 만드는 천연 비누와 재료 이야기를 블로그에 쓰고, 방문자가 글에 좋아요를 누를 수 있다. 비누 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
