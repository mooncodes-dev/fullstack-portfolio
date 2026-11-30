import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 기타 연습 소개 페이지",
  description: "기타 연습 곡과 연주 영상을 소개하고, 곡 이름으로 검색할 수 있다. 방문자가 연습 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
