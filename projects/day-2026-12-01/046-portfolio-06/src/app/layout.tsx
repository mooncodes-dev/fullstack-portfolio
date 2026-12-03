import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "웹디자인 포트폴리오",
  description: "디자인한 웹사이트와 화면을 올리고, 사이트 이름으로 작품을 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
