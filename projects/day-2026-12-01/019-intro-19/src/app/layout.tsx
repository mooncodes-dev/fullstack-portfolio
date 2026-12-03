import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 한지공예 장인 소개 페이지",
  description: "한지공예 장인의 작업 과정과 한지 작품을 소개하고, 작품 이름으로 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
