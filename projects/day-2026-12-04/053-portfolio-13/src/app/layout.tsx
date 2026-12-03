import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "대나무 공예가 포트폴리오 사이트",
  description: "대나무 공예가의 바구니와 대나무 소품을 포트폴리오로 보여주고, 방문자가 작품에 좋아요를 누를 수 있다. 작품 이름으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
