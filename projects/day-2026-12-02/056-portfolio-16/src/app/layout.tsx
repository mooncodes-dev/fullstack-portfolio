import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "특수분장 아티스트 포트폴리오",
  description: "메이크업 작업물과 전후 사진을 소개하고, 스타일 이름으로 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
