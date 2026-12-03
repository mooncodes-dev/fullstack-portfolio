import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "여행 사진작가 포트폴리오",
  description: "사진 작업물과 촬영 장소를 소개하고, 사진 제목으로 검색할 수 있다. 방문자가 사진에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
