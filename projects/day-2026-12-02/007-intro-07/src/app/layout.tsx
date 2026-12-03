import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 주말 라이딩 소개 페이지",
  description: "자전거 라이딩 코스와 라이딩 기록을 소개하고, 코스 이름으로 검색할 수 있다. 방문자가 코스에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
