import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑카 포럼",
  description: "캠핑카 여행과 주차 정보를 토론하고, 장소 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
