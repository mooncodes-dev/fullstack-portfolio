import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "거리 음악가의 자기소개 페이지",
  description: "거리 공연 경험과 연주 영상을 소개하고, 곡 이름으로 검색할 수 있다. 방문자가 연주에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
